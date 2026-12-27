"""Profile service HTTP API. Run: uvicorn profile_service.main:app"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from bodyscript_kit import ServiceSettings, create_app
from bodyscript_kit.db import Database
from bodyscript_kit.events import publisher_for

from .api import admin, router
from .directory import KeycloakDirectory
from .users import account, users


class ProfileSettings(ServiceSettings):
    # Keycloak Admin API, used by the admin portal's user management (D41)
    keycloak_url: str = "http://localhost:8080"
    keycloak_realm: str = "bodyscript"
    user_admin_client_id: str = "bodyscript-user-admin"
    user_admin_client_secret: str | None = None  # unset: user management answers 503


def build_app(settings: ProfileSettings | None = None, **overrides) -> FastAPI:
    settings = settings or ProfileSettings(service_name="profile")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.db = overrides.get("db") or Database(settings.database_url)
        app.state.publisher = overrides.get("publisher") or publisher_for(settings.rabbitmq_url)
        keycloak = None
        if "directory" in overrides:
            app.state.directory = overrides["directory"]
        elif settings.user_admin_client_secret:
            keycloak = KeycloakDirectory(
                settings.keycloak_url,
                settings.keycloak_realm,
                settings.user_admin_client_id,
                settings.user_admin_client_secret,
            )
            app.state.directory = keycloak
        else:
            app.state.directory = None
        yield
        if keycloak is not None:
            await keycloak.close()
        await app.state.db.dispose()

    async def database(app: FastAPI) -> None:
        await app.state.db.ping()

    return create_app(
        settings,
        title="BodyScript profile service",
        routers=[router, account, admin, users],
        lifespan=lifespan,
        ready_checks=[database],
        verifier=overrides.get("verifier"),
    )


app = build_app()
