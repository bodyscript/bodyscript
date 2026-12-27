import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select, update

from bodyscript_kit.auth import CurrentUser, require_role
from bodyscript_kit.db import Session, utcnow

from .models import Device, Notification

router = APIRouter(prefix="/v1/notifications", tags=["notifications"])
admin = APIRouter(prefix="/v1/admin/notifications", tags=["admin"])


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: str
    title: str
    body: str
    data: dict[str, Any]
    created_at: datetime
    read_at: datetime | None


class Inbox(BaseModel):
    unread: int
    items: list[NotificationOut]


class DeviceIn(BaseModel):
    token: str = Field(min_length=10, max_length=512)
    platform: Literal["ios", "android", "web"]


class NotificationStats(BaseModel):
    devices: int
    devices_by_platform: dict[str, int]
    sent_last_7_days: int


@router.get("", response_model=Inbox)
async def inbox(session: Session, user: CurrentUser, limit: Annotated[int, Query(ge=1, le=200)] = 50) -> Inbox:
    items = await session.scalars(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    )
    unread = await session.scalar(
        select(func.count()).where(Notification.user_id == user.id, Notification.read_at.is_(None))
    )
    return Inbox(unread=unread or 0, items=[NotificationOut.model_validate(n) for n in items])


@router.post("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(notification_id: uuid.UUID, session: Session, user: CurrentUser) -> None:
    note = await session.get(Notification, notification_id)
    if note is None or note.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notification not found.")
    note.read_at = note.read_at or utcnow()
    await session.commit()


@router.post("/read-all", status_code=status.HTTP_204_NO_CONTENT)
async def mark_all_read(session: Session, user: CurrentUser) -> None:
    await session.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=utcnow())
    )
    await session.commit()


@router.put("/devices", status_code=status.HTTP_204_NO_CONTENT)
async def register_device(body: DeviceIn, session: Session, user: CurrentUser) -> None:
    """Call after sign-in and whenever the push token changes. A token moves with whoever signed in last."""
    await session.merge(Device(token=body.token, user_id=user.id, platform=body.platform, last_seen_at=utcnow()))
    await session.commit()


@router.delete("/devices/{token}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_device(token: str, session: Session, user: CurrentUser) -> None:
    """Call on sign-out so the phone stops getting this user's notifications."""
    await session.execute(delete(Device).where(Device.token == token, Device.user_id == user.id))
    await session.commit()


@admin.get("/stats", response_model=NotificationStats, dependencies=[require_role("admin")])
async def stats(session: Session) -> NotificationStats:
    platforms = dict((await session.execute(select(Device.platform, func.count()).group_by(Device.platform))).all())
    since = utcnow().replace(microsecond=0)
    from datetime import timedelta

    recent = await session.scalar(select(func.count()).where(Notification.created_at >= since - timedelta(days=7)))
    return NotificationStats(
        devices=sum(platforms.values()), devices_by_platform=platforms, sent_last_7_days=recent or 0
    )
