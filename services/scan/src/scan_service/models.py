import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from bodyscript_kit.db import Base, utcnow


class Scan(Base):
    __tablename__ = "scans"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(64))
    object_key: Mapped[str] = mapped_column(String(512))
    source: Mapped[str | None] = mapped_column(String(32))
    answers: Mapped[dict[str, Any]]
    values: Mapped[dict[str, Any] | None]
    flags: Mapped[list[str]] = mapped_column(default=list)
    nutrition: Mapped[dict[str, Any] | None]
    plan: Mapped[dict[str, Any] | None]
    plan_error: Mapped[str | None] = mapped_column(String(500))
    error: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
    completed_at: Mapped[datetime | None]

    @property
    def workflow_id(self) -> str:
        return f"scan-{self.id}"
