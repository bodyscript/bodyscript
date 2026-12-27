"""Migration tests (D30): each service's Alembic migrations against a real PostgreSQL 17.

For every service with a database:
- the migrations build exactly the tables its SQLAlchemy models describe (no drift between models and migrations),
- they can be undone to an empty database and applied again (so a bad release can be rolled back).

    uv run pytest system-tests/integration -q        (needs Docker)
"""

import asyncio
import importlib

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from bodyscript_kit.db import Base

SERVICES_WITH_DATABASES = ("scan", "profile", "catalog", "progress", "notification")  # as in system-tests/conftest.py

pytestmark = pytest.mark.postgres

for service in SERVICES_WITH_DATABASES:
    importlib.import_module(f"{service}_service.models")  # registers each service's tables on Base.metadata


def tables_of(service: str) -> set[str]:
    module = f"{service}_service.models"
    return {table.name for table in Base.metadata.sorted_tables if _owner(table) == module}


def _owner(table) -> str | None:
    for mapper in Base.registry.mappers:
        if mapper.local_table is table:
            return mapper.class_.__module__
    return None


async def differences(url: str, service: str) -> list:
    """What Alembic would still have to change to make the database match the service's models."""
    own = tables_of(service)
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:

            def compare(sync_connection):
                context = MigrationContext.configure(
                    sync_connection,
                    opts={
                        "compare_type": True,
                        "compare_server_default": False,
                        # only this service's tables: the shared metadata holds every service's models
                        "include_object": lambda obj, name, kind, reflected, other: kind != "table" or name in own,
                    },
                )
                return compare_metadata(context, Base.metadata)

            return await connection.run_sync(compare)
    finally:
        await engine.dispose()


async def table_names(url: str) -> set[str]:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            return set(await connection.run_sync(lambda c: inspect(c).get_table_names())) - {"alembic_version"}
    finally:
        await engine.dispose()


@pytest.mark.parametrize("service", SERVICES_WITH_DATABASES)
def test_migrations_match_the_models(migrated_database, service):
    url = migrated_database(service, f"migrations_{service}")
    assert asyncio.run(table_names(url)) == tables_of(service)
    assert asyncio.run(differences(url, service)) == []


@pytest.mark.parametrize("service", SERVICES_WITH_DATABASES)
def test_migrations_undo_and_apply_again(migrated_database, run_migrations, service):
    url = migrated_database(service, f"roundtrip_{service}")
    run_migrations(service, url, "base", down=True)
    assert asyncio.run(table_names(url)) == set()
    run_migrations(service, url, "head")
    assert asyncio.run(table_names(url)) == tables_of(service)
