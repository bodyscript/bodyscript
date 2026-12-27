"""Shared fixtures for the cross-service tests: one real PostgreSQL (Testcontainers) per test run.

Each service gets its own database there, built by that service's own Alembic migrations, exactly as in production
(D12). The tests that need it are skipped when Docker is not available.
"""

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

ROOT = Path(__file__).resolve().parents[1]
# Testcontainers' cleanup container mounts the Docker socket; Docker Desktop on macOS only shares it at this path.
os.environ.setdefault("TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE", "/var/run/docker.sock")
# The reaper container races Docker Desktop's port publishing; the `with` block below already removes the server.
os.environ.setdefault("TESTCONTAINERS_RYUK_DISABLED", "true")
SERVICES_WITH_DATABASES = ("scan", "profile", "catalog", "progress", "notification")


def docker_available() -> bool:
    try:
        import docker

        docker.from_env().ping()
        return True
    except Exception:
        return False


@pytest.fixture(scope="session")
def postgres_server() -> Iterator[str]:
    """Address of a throwaway PostgreSQL 17 server, as a SQLAlchemy URL without a database name."""
    if not docker_available():
        pytest.skip("Docker is not available, so there is no PostgreSQL to test against")
    from testcontainers.community.postgres import PostgresContainer

    with PostgresContainer("postgres:17-alpine", driver="asyncpg") as server:
        url = server.get_connection_url()
        yield url.rsplit("/", 1)[0]


@pytest.fixture(scope="session")
def migrated_database(postgres_server: str) -> Callable[[str, str], str]:
    """Create a fresh database and run one service's migrations on it. Returns its SQLAlchemy URL."""
    import asyncio

    import asyncpg

    async def create(name: str) -> None:
        dsn = postgres_server.replace("postgresql+asyncpg", "postgresql") + "/postgres"
        connection = await asyncpg.connect(dsn)
        try:
            await connection.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
            await connection.execute(f'CREATE DATABASE "{name}"')
        finally:
            await connection.close()

    def make(service: str, name: str) -> str:
        asyncio.run(create(name))
        url = f"{postgres_server}/{name}"
        migrate(service, url, "head")
        return url

    return make


@pytest.fixture(scope="session")
def run_migrations() -> Callable[..., None]:
    """`migrate` below, for tests that move a database between revisions themselves."""
    return migrate


def migrate(service: str, url: str, revision: str, *, down: bool = False) -> None:
    """Run a service's Alembic migrations against `url`, as its `*-migrate` container does."""
    config = Config(str(ROOT / "services" / service / "alembic.ini"))
    previous = os.environ.get("BODYSCRIPT_DATABASE_URL")
    os.environ["BODYSCRIPT_DATABASE_URL"] = url
    try:
        (command.downgrade if down else command.upgrade)(config, revision)
    finally:
        if previous is None:
            os.environ.pop("BODYSCRIPT_DATABASE_URL", None)
        else:
            os.environ["BODYSCRIPT_DATABASE_URL"] = previous
