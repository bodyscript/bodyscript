from datetime import datetime
from typing import Any

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from bodyscript_kit.db import Base, utcnow


class Profile(Base):
    __tablename__ = "profiles"

    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str | None] = mapped_column(String(100))
    language: Mapped[str] = mapped_column(String(5), default="en")
    answers: Mapped[dict[str, Any] | None]
    health_disclaimer_accepted_at: Mapped[datetime | None]
    ai_consent_at: Mapped[datetime | None]  # when the user allowed AI plans; None: not allowed
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
