"""Contract tests (D30): every API service answers the way its OpenAPI spec says.

Schemathesis reads each service's live spec, generates requests for every operation (valid and edge-case values),
sends them to the service and checks every answer: no server errors, documented status codes, content types and
response bodies. Each service runs on its own real PostgreSQL database built by its own migrations; Temporal, storage,
the broker and Keycloak are fakes, as in the services' own tests.

Not checked: that every schema-valid request is accepted and every invalid one refused. The services validate beyond
the schema on purpose (questionnaire answers are cleaned leniently by bodyscript_core), so those two checks would
report business rules, not contract breaks.

    uv run pytest system-tests/contract -q
"""

import tempfile
from datetime import UTC, datetime
from pathlib import Path

import pytest
import schemathesis
from fastapi import FastAPI
from fastapi.testclient import TestClient
from schemathesis.specs.openapi.checks import negative_data_rejection, positive_data_acceptance
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import catalog_service.models  # noqa: F401  (registers the tables)
import notification_service.models  # noqa: F401
import profile_service.models  # noqa: F401
import progress_service.models  # noqa: F401
import scan_service.models  # noqa: F401
from bodyscript_kit import ServiceSettings
from bodyscript_kit.db import Database
from bodyscript_kit.events import MemoryPublisher
from bodyscript_kit.storage import LocalStore
from bodyscript_kit.testing import TestKeys
from catalog_service.main import build_app as catalog_app
from notification_service.config import NotificationSettings
from notification_service.main import build_app as notification_app
from profile_service.directory import Account, MemoryDirectory
from profile_service.main import ProfileSettings
from profile_service.main import build_app as profile_app
from progress_service.main import build_app as progress_app
from scan_service.config import ScanSettings
from scan_service.main import build_app as scan_app

KEYS = TestKeys()
WORKDIR = Path(tempfile.mkdtemp(prefix="bodyscript-contract-"))


class FakeTemporal:
    async def start_workflow(self, *args, **kwargs):
        return None

    def get_workflow_handle(self, workflow_id):
        return self

    async def signal(self, *args, **kwargs):
        return None

    async def terminate(self, *args, **kwargs):
        return None


def database() -> Database:
    """Pointed at its real PostgreSQL database by the `databases` fixture, before any request is sent."""
    return Database("sqlite+aiosqlite://")


def point(db: Database, url: str) -> None:
    # No connection pool, so the app may use the database from whichever event loop serves the request.
    db.engine = create_async_engine(url, poolclass=NullPool)
    db.sessions = async_sessionmaker(db.engine, expire_on_commit=False)


ACCOUNT = Account(
    id="contract-user",
    email="someone@example.com",
    name="Some One",
    enabled=True,
    created_at=datetime(2026, 12, 1, tzinfo=UTC),
)

DATABASES = {name: database() for name in ("scan", "profile", "catalog", "progress", "notification")}
APPS: dict[str, FastAPI] = {
    "scan": scan_app(
        ScanSettings(),
        db=DATABASES["scan"],
        store=LocalStore(WORKDIR / "objects"),
        temporal=FakeTemporal(),
        publisher=MemoryPublisher(),
        verifier=KEYS.verifier(),
    ),
    "profile": profile_app(
        ProfileSettings(),
        db=DATABASES["profile"],
        publisher=MemoryPublisher(),
        verifier=KEYS.verifier(),
        directory=MemoryDirectory([ACCOUNT]),
    ),
    "catalog": catalog_app(ServiceSettings(), db=DATABASES["catalog"], verifier=KEYS.verifier()),
    "progress": progress_app(ServiceSettings(), db=DATABASES["progress"], verifier=KEYS.verifier()),
    "notification": notification_app(NotificationSettings(), db=DATABASES["notification"], verifier=KEYS.verifier()),
}


@pytest.fixture(scope="module", autouse=True)
def databases(migrated_database):
    """Give every service its own migrated PostgreSQL database, then run each app's startup once."""
    clients = []
    for name, db in DATABASES.items():
        point(db, migrated_database(name, f"contract_{name}"))
        client = TestClient(APPS[name])
        client.__enter__()
        clients.append(client)
    yield
    for client in clients:
        client.__exit__(None, None, None)


scan = schemathesis.openapi.from_asgi("/openapi.json", APPS["scan"])
profile = schemathesis.openapi.from_asgi("/openapi.json", APPS["profile"])
catalog = schemathesis.openapi.from_asgi("/openapi.json", APPS["catalog"])
progress = schemathesis.openapi.from_asgi("/openapi.json", APPS["progress"])
notification = schemathesis.openapi.from_asgi("/openapi.json", APPS["notification"])

pytestmark = pytest.mark.contract


def admin() -> dict[str, str]:
    """A fresh admin token for each request (test tokens last five minutes)."""
    return KEYS.headers("contract-admin", roles=("user", "admin"))


BUSINESS_RULES = [positive_data_acceptance, negative_data_rejection]  # see the module docstring


@scan.parametrize()
def test_scan_service(case):
    case.call_and_validate(headers=admin(), excluded_checks=BUSINESS_RULES)


@profile.parametrize()
def test_profile_service(case):
    case.call_and_validate(headers=admin(), excluded_checks=BUSINESS_RULES)


@catalog.parametrize()
def test_catalog_service(case):
    case.call_and_validate(headers=admin(), excluded_checks=BUSINESS_RULES)


@progress.parametrize()
def test_progress_service(case):
    case.call_and_validate(headers=admin(), excluded_checks=BUSINESS_RULES)


@notification.parametrize()
def test_notification_service(case):
    case.call_and_validate(headers=admin(), excluded_checks=BUSINESS_RULES)
