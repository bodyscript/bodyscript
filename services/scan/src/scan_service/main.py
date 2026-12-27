"""Scan service HTTP API. Run: uvicorn scan_service.main:app"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from bodyscript_kit import create_app
from bodyscript_kit.db import Database
from bodyscript_kit.events import publisher_for
from bodyscript_kit.storage import store_from_settings
from bodyscript_kit.temporal import connect_temporal

from .api import admin, router
from .config import ScanSettings


def build_app(settings: ScanSettings | None = None, **overrides) -> FastAPI:
    settings = settings or ScanSettings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.db = overrides.get("db") or Database(settings.database_url)
        app.state.store = overrides.get("store") or store_from_settings(settings)
        app.state.publisher = overrides.get("publisher") or publisher_for(settings.rabbitmq_url)
        temporal = overrides.get("temporal")

        async def get_temporal():
            nonlocal temporal
            if temporal is None:
                temporal = await connect_temporal(settings, attempts=3)
            return temporal

        app.state.get_temporal = get_temporal
        yield
        await app.state.db.dispose()

    async def database(app: FastAPI) -> None:
        await app.state.db.ping()

    return create_app(
        settings,
        title="BodyScript scan service",
        routers=[router, admin],
        lifespan=lifespan,
        ready_checks=[database],
        verifier=overrides.get("verifier"),
    )


app = build_app()
