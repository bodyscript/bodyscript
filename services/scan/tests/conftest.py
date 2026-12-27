import pytest
from fastapi.testclient import TestClient

from bodyscript_kit.db import Database
from bodyscript_kit.events import MemoryPublisher
from bodyscript_kit.storage import LocalStore
from bodyscript_kit.testing import TestKeys
from scan_service.config import ScanSettings
from scan_service.main import build_app
from scan_service.models import Scan

ANSWERS = {
    "activity": "moderate",
    "goal": "lose_fat",
    "experience": "beginner",
    "equipment": "gym",
    "days_per_week": 3,
    "injuries": "none",
    "diet": "halal",
    "allergies": ["nuts"],
}


class FakeHandle:
    def __init__(self, temporal, workflow_id):
        self.temporal, self.workflow_id = temporal, workflow_id

    async def signal(self, signal, arg):
        self.temporal.signals.append((self.workflow_id, signal.__name__, arg))

    async def terminate(self, reason):
        self.temporal.terminated.append(self.workflow_id)


class FakeTemporal:
    def __init__(self):
        self.started, self.signals, self.terminated = [], [], []

    async def start_workflow(self, run, arg, id, task_queue):
        self.started.append((id, arg, task_queue))

    def get_workflow_handle(self, workflow_id):
        return FakeHandle(self, workflow_id)


@pytest.fixture
def keys():
    return TestKeys()


@pytest.fixture
def temporal():
    return FakeTemporal()


@pytest.fixture
def db(tmp_path):
    return Database(f"sqlite+aiosqlite:///{tmp_path}/scan.db")


@pytest.fixture
def store(tmp_path):
    return LocalStore(tmp_path / "objects")


@pytest.fixture
def publisher():
    return MemoryPublisher()


@pytest.fixture
def client(keys, temporal, db, store, publisher):
    app = build_app(
        ScanSettings(), db=db, store=store, temporal=temporal, publisher=publisher, verifier=keys.verifier()
    )
    with TestClient(app) as c:
        c.portal.call(db.create_all)
        yield c


@pytest.fixture
def set_scan(client, db):
    """Change a stored scan directly, as the workflow would."""

    def change(scan_id, **fields):
        async def run():
            async with db.sessions() as session:
                scan = await session.get(Scan, scan_id)
                for key, value in fields.items():
                    setattr(scan, key, value)
                await session.commit()

        client.portal.call(run)

    return change
