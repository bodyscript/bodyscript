"""Accounts: admin user management (D41), and deleting your own account.

Accounts come from Keycloak; the profile adds whether the person finished onboarding and their language.
No health data is returned (D39).
"""

import logging
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import select

from bodyscript_contracts import Event, EventType
from bodyscript_kit import ErrorOut
from bodyscript_kit.auth import CurrentUser, require_role
from bodyscript_kit.db import Session

from .directory import Directory, DirectoryError
from .models import Profile

log = logging.getLogger(__name__)
users = APIRouter(
    prefix="/v1/admin/users",
    tags=["admin"],
    dependencies=[require_role("admin")],
    responses={
        503: {"model": ErrorOut, "description": "User management is not set up on this server"},
    },
)

account = APIRouter(prefix="/v1/profile/me/account", tags=["profile"])


class UserOut(BaseModel):
    id: str
    email: str | None
    name: str | None
    enabled: bool
    is_admin: bool
    created_at: datetime | None
    onboarded: bool
    language: Literal["en", "tr"] | None


class UserPage(BaseModel):
    total: int
    items: list[UserOut]


class UserAction(BaseModel):
    action: Literal["enable", "disable", "password_reset"]


def directory(request: Request) -> Directory:
    found = request.app.state.directory
    if found is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "User management is not set up on this server.")
    return found


Accounts = Annotated[Directory, Depends(directory)]


def _unavailable(error: DirectoryError) -> HTTPException:
    log.warning("user directory: %s", error)
    return HTTPException(status.HTTP_502_BAD_GATEWAY, "The account server did not answer. Try again in a moment.")


async def _with_profiles(session, accounts) -> list[UserOut]:
    ids = [account.id for account in accounts]
    profiles = {p.user_id: p for p in await session.scalars(select(Profile).where(Profile.user_id.in_(ids)))}
    result = []
    for account in accounts:
        profile = profiles.get(account.id)
        result.append(
            UserOut(
                id=account.id,
                email=account.email,
                name=account.name or (profile.display_name if profile else None),
                enabled=account.enabled,
                is_admin=account.is_admin,
                created_at=account.created_at,
                onboarded=bool(profile and profile.answers and profile.health_disclaimer_accepted_at),
                language=profile.language if profile else None,  # type: ignore[arg-type]
            )
        )
    return result


@users.get("", response_model=UserPage)
async def list_users(
    session: Session,
    accounts: Accounts,
    q: Annotated[str | None, Query(max_length=100)] = None,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> UserPage:
    try:
        page = await accounts.search(q.strip() if q else None, offset, limit)
    except DirectoryError as error:
        raise _unavailable(error) from error
    return UserPage(total=page.total, items=await _with_profiles(session, page.items))


@users.post(
    "/{user_id}",
    response_model=UserOut,
    responses={
        409: {"model": ErrorOut, "description": "The change isn't allowed for this account"},
    },
)
async def act_on_user(
    user_id: str, body: UserAction, session: Session, accounts: Accounts, admin: CurrentUser
) -> UserOut:
    if user_id == admin.id and body.action == "disable":
        raise HTTPException(status.HTTP_409_CONFLICT, "You can't disable your own account.")
    try:
        account = await accounts.get(user_id)
        if account is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
        if body.action == "password_reset":
            if not account.enabled:
                raise HTTPException(status.HTTP_409_CONFLICT, "Enable the account before sending a password reset.")
            await accounts.send_password_reset(user_id)
        else:
            await accounts.set_enabled(user_id, body.action == "enable")
            account.enabled = body.action == "enable"
    except DirectoryError as error:
        raise _unavailable(error) from error
    # who did what to whom, for the logs (an audit trail of admin actions)
    log.info("admin %s: %s user %s", admin.id, body.action, user_id)
    return (await _with_profiles(session, [account]))[0]


@account.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        409: {"model": ErrorOut, "description": "Administrators can't delete their own account"},
        503: {"model": ErrorOut, "description": "User management is not set up on this server"},
    },
)
async def delete_my_account(request: Request, session: Session, accounts: Accounts, user: CurrentUser) -> None:
    """Delete the caller's sign-in account and everything stored about them, for good."""
    try:
        # asked first, so nothing is deleted while the account server is down
        found = await accounts.get(user.id)
        if user.has_role("admin") or (found and found.is_admin):
            raise HTTPException(status.HTTP_409_CONFLICT, "Administrator accounts can't be deleted from the app.")
        # the other services delete their own data (scans and files, progress, notifications) when they hear this
        await request.app.state.publisher.publish(
            Event(type=EventType.ACCOUNT_DELETED, source="profile", subject=user.id)
        )
        profile = await session.get(Profile, user.id)
        if profile is not None:
            await session.delete(profile)
            await session.commit()
        await accounts.delete(user.id)  # last: if it fails, the user can still sign in and try again
    except DirectoryError as error:
        raise _unavailable(error) from error
    log.info("user %s deleted their account", user.id)
