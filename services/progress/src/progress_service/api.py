from datetime import datetime

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, func, select

from bodyscript_contracts import Adaptation
from bodyscript_kit.auth import CurrentUser, require_role
from bodyscript_kit.db import Session, utcnow

from . import analysis
from .models import Measurement
from .store import history

router = APIRouter(prefix="/v1/progress", tags=["progress"])
admin = APIRouter(prefix="/v1/admin/progress", tags=["admin"])


class MeasurementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    scan_id: str
    measured_at: datetime
    goal: str
    weight_kg: float
    bfm_kg: float
    smm_kg: float
    pbf_percent: float
    ffm_kg: float
    bmr_kcal: int
    calories_kcal: int | None
    adjustment_percent: int


class ProgressOut(BaseModel):
    measurements: list[MeasurementOut]
    change_since_previous: dict[str, float] | None
    change_since_first: dict[str, float] | None
    insights: list[dict]
    next_adjustment: Adaptation | None  # what the next scan's plan will use, for the current goal


class ProgressStats(BaseModel):
    users: int
    measurements: int
    users_with_progress: int


def out(m: Measurement) -> MeasurementOut:
    return MeasurementOut.model_validate({**m.__dict__, "scan_id": str(m.scan_id)})


@router.get("/me", response_model=ProgressOut)
async def my_progress(session: Session, user: CurrentUser) -> ProgressOut:
    rows = await history(session, user.id)
    points = analysis.snapshots(rows)
    since_previous, since_first = analysis.changes(points)
    goal = points[-1].goal if points else None
    return ProgressOut(
        measurements=[out(m) for m in rows],
        change_since_previous=since_previous,
        change_since_first=since_first,
        insights=analysis.insights(points),
        next_adjustment=analysis.adaptation(points, goal, utcnow()) if goal else None,
    )


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def forget_me(session: Session, user: CurrentUser) -> None:
    await session.execute(delete(Measurement).where(Measurement.user_id == user.id))
    await session.commit()


@admin.get("/stats", response_model=ProgressStats, dependencies=[require_role("admin")])
async def stats(session: Session) -> ProgressStats:
    per_user = (await session.execute(select(Measurement.user_id, func.count()).group_by(Measurement.user_id))).all()
    return ProgressStats(
        users=len(per_user),
        measurements=sum(count for _, count in per_user),
        users_with_progress=sum(1 for _, count in per_user if count >= 2),
    )
