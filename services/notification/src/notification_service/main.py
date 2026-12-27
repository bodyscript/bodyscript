"""Notification service HTTP API. Run: uvicorn notification_service.main:app"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from bodyscript_kit import create_app
from bodyscript_kit.db import Database

from .api import admin, router
from .config import NotificationSettings


def build_app(settings: NotificationSettings | None = None, **overrides) -> FastAPI:
    settings = settings or NotificationSettings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.db = overrides.get("db") or Database(settings.database_url)
        yield
        await app.state.db.dispose()

    async def database(app: FastAPI) -> None:
        await app.state.db.ping()

    return create_app(
        settings,
        title="BodyScript notification service",
        routers=[router, admin],
        lifespan=lifespan,
        ready_checks=[database],
        verifier=overrides.get("verifier"),
    )


app = build_app()
