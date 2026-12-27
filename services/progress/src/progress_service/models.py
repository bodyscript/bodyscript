import uuid
from datetime import datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from bodyscript_kit.db import Base


class Measurement(Base):
    """One completed scan, as announced by the scan service's scan.completed event."""

    __tablename__ = "measurements"

    scan_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    measured_at: Mapped[datetime] = mapped_column(index=True)
    goal: Mapped[str] = mapped_column(String(20))
    weight_kg: Mapped[float]
    bfm_kg: Mapped[float]
    smm_kg: Mapped[float]
    pbf_percent: Mapped[float]
    ffm_kg: Mapped[float]
    bmr_kcal: Mapped[int]
    calories_kcal: Mapped[int | None]
    adjustment_percent: Mapped[int] = mapped_column(default=0)
