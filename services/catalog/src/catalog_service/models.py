from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from bodyscript_kit.db import Base, utcnow


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)  # plans refer to exercises by name
    level: Mapped[str] = mapped_column(String(20), index=True)
    equipment: Mapped[str] = mapped_column(String(40), index=True)
    home_ok: Mapped[bool]
    mechanic: Mapped[str | None] = mapped_column(String(20))
    muscles: Mapped[list[str]]
    images: Mapped[list[str]]
    instructions: Mapped[list[str]]
    enabled: Mapped[bool] = mapped_column(default=True, index=True)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


def allowed_levels(experience: str) -> list[str]:
    """Same rule as bodyscript_core.planning.load_exercises: beginners get beginner exercises only."""
    return ["beginner"] if experience == "beginner" else ["beginner", "intermediate"]
