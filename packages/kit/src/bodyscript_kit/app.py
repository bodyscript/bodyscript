"""Build a FastAPI app with the parts every service needs."""

import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import DataError

from .auth import TokenVerifier
from .limits import counter_for
from .logging import setup_logging
from .settings import ServiceSettings

log = logging.getLogger(__name__)


class ErrorOut(BaseModel):
    """Every error the services send themselves: one sentence the apps can show as it is."""

    detail: str


# Documented on every operation it can happen to, so clients (and the contract tests) know the whole set of answers.
SIGNED_IN = {
    "401": {"description": "Not signed in, or the session has expired", "model": ErrorOut},
    "403": {"description": "Signed in without access to this", "model": ErrorOut},
    "429": {"description": "Too many requests; Retry-After says how many seconds to wait", "model": ErrorOut},
}
NOT_FOUND = {"404": {"description": "Not found", "model": ErrorOut}}
UNREADABLE = {"400": {"description": "The request body could not be read", "model": ErrorOut}}

ReadyCheck = Callable[[FastAPI], Awaitable[None]]
Lifespan = Callable[[FastAPI], Any]


def create_app(
    settings: ServiceSettings,
    *,
    title: str,
    routers: Sequence[APIRouter],
    lifespan: Lifespan | None = None,
    ready_checks: Sequence[ReadyCheck] = (),
    verifier: TokenVerifier | None = None,
    version: str = "0.1.0",
) -> FastAPI:
    setup_logging(settings.log_level, settings.service_name)

    @asynccontextmanager
    async def run(app: FastAPI) -> AsyncIterator[None]:
        if lifespan is None:
            yield
        else:
            async with lifespan(app):
                yield

    app = FastAPI(title=title, version=version, lifespan=run, docs_url="/docs", openapi_url="/openapi.json")
    app.state.settings = settings
    app.state.counter = counter_for(settings.valkey_url)
    app.state.verifier = verifier or TokenVerifier(settings.auth_issuer, settings.jwks_url, settings.auth_audience)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        allow_credentials=True,
    )

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex
        request.state.request_id = rid
        response = await call_next(request)
        response.headers["x-request-id"] = rid
        return response

    @app.exception_handler(DataError)
    async def unstorable(request: Request, error: DataError) -> JSONResponse:
        # The database refused a value that passed validation (a NUL character, a number out of range): the
        # request is at fault, not the server.
        log.warning("database refused a value on %s %s: %s", request.method, request.url.path, error.orig)
        return JSONResponse(
            {"detail": "Some of the values sent can't be stored. Check for unusual characters or very large numbers."},
            status_code=422,
        )

    @app.exception_handler(Exception)
    async def unexpected(request: Request, error: Exception) -> JSONResponse:
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse({"detail": "Something went wrong on our side. Please try again."}, status_code=500)

    @app.get("/health/live", tags=["health"], include_in_schema=False)
    async def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready", tags=["health"], include_in_schema=False)
    async def ready() -> JSONResponse:
        problems = {}
        for check in ready_checks:
            try:
                await check(app)
            except Exception as error:
                problems[getattr(check, "__name__", "check")] = str(error)
        if problems:
            return JSONResponse({"status": "unavailable", "problems": problems}, status_code=503)
        return JSONResponse({"status": "ok"})

    for router in routers:
        app.include_router(router)
    document_errors(app)
    return app


def document_errors(app: FastAPI) -> None:
    """Add the shared error answers to the OpenAPI spec.

    401/403/429 go on every operation that needs a token, 404 on every operation with an id in its path, 400 on every
    operation with a body (FastAPI's answer to one it can't parse), and the 422
    body allows the one-sentence form the services use for their own checks as well as FastAPI's field errors.
    """
    build = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        document = build()
        error_ref = {"$ref": "#/components/schemas/ErrorOut"}
        for path, operations in document.get("paths", {}).items():
            for operation in operations.values():
                responses = operation.setdefault("responses", {})
                extra = dict(SIGNED_IN) if operation.get("security") else {}
                if "{" in path:
                    extra.update(NOT_FOUND)
                if "requestBody" in operation:
                    extra.update(UNREADABLE)
                for code, answer in extra.items():
                    responses.setdefault(
                        code,
                        {"description": answer["description"], "content": {"application/json": {"schema": error_ref}}},
                    )
        schemas = document.setdefault("components", {}).setdefault("schemas", {})
        schemas["ErrorOut"] = ErrorOut.model_json_schema()
        validation = schemas.get("HTTPValidationError")
        if validation:
            detail = validation["properties"]["detail"]
            validation["properties"]["detail"] = {
                "anyOf": [{k: v for k, v in detail.items() if k != "title"}, {"type": "string"}],
                "title": "Detail",
            }
        app.openapi_schema = document
        return document

    app.openapi = openapi  # type: ignore[method-assign]
