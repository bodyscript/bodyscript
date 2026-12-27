from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from bodyscript_kit import ErrorOut
from bodyscript_kit.auth import CurrentUser, require_role
from bodyscript_kit.db import Session

from .models import Exercise

router = APIRouter(prefix="/v1/catalog", tags=["catalog"])
admin = APIRouter(prefix="/v1/admin/catalog", tags=["admin"])


class ExerciseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    level: str
    equipment: str
    home_ok: bool
    mechanic: str | None
    muscles: list[str]
    images: list[str]
    instructions: list[str]
    enabled: bool
    updated_at: datetime


class ExercisePage(BaseModel):
    total: int
    items: list[ExerciseOut]


class ExerciseEdit(BaseModel):
    """What admins may change. Names stay fixed because saved plans refer to them."""

    enabled: bool | None = None
    level: Literal["beginner", "intermediate"] | None = None
    home_ok: bool | None = None
    instructions: list[Annotated[str, Field(min_length=3, max_length=600)]] | None = Field(
        default=None, min_length=1, max_length=20
    )


class CatalogStats(BaseModel):
    total: int
    enabled: int
    by_level: dict[str, int]
    by_equipment: dict[str, int]


@router.get("/exercises", response_model=ExercisePage)
async def list_exercises(
    session: Session,
    user: CurrentUser,
    q: str | None = None,
    level: str | None = None,
    equipment: str | None = None,
    muscle: str | None = None,
    home_ok: bool | None = None,
    include_disabled: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> ExercisePage:
    query = select(Exercise).order_by(Exercise.name)
    if not (include_disabled and user.has_role("admin")):
        query = query.where(Exercise.enabled.is_(True))
    if q:
        query = query.where(func.lower(Exercise.name).contains(q.lower()))
    if level:
        query = query.where(Exercise.level == level)
    if equipment:
        query = query.where(Exercise.equipment == equipment)
    if home_ok is not None:
        query = query.where(Exercise.home_ok.is_(home_ok))
    rows = list(await session.scalars(query))
    if muscle:  # muscles is a JSON list; 504 rows are cheap to filter here
        rows = [ex for ex in rows if muscle in ex.muscles]
    return ExercisePage(total=len(rows), items=[ExerciseOut.model_validate(ex) for ex in rows[offset : offset + limit]])


@router.get("/muscles", response_model=list[str])
async def muscles(session: Session, user: CurrentUser) -> list[str]:
    found: set[str] = set()
    for ex in await session.scalars(select(Exercise).where(Exercise.enabled.is_(True))):
        found.update(ex.muscles)
    return sorted(found)


@router.get("/exercises/{exercise_id}", response_model=ExerciseOut)
async def get_exercise(exercise_id: str, session: Session, user: CurrentUser) -> Exercise:
    exercise = await session.get(Exercise, exercise_id)
    if exercise is None or (not exercise.enabled and not user.has_role("admin")):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exercise not found.")
    return exercise


@admin.patch(
    "/exercises/{exercise_id}",
    response_model=ExerciseOut,
    dependencies=[require_role("admin")],
    responses={
        409: {"model": ErrorOut, "description": "The last enabled exercise can't be disabled"},
    },
)
async def edit_exercise(exercise_id: str, body: ExerciseEdit, session: Session) -> Exercise:
    exercise = await session.get(Exercise, exercise_id)
    if exercise is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exercise not found.")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(exercise, field, value)
    if exercise.enabled:
        enabled_left = True
    else:
        enabled_left = await session.scalar(
            select(func.count()).where(Exercise.enabled.is_(True), Exercise.id != exercise.id)
        )
    if not enabled_left:
        raise HTTPException(status.HTTP_409_CONFLICT, "At least one exercise must stay enabled.")
    await session.commit()
    return exercise


@admin.get("/stats", response_model=CatalogStats, dependencies=[require_role("admin")])
async def stats(session: Session) -> CatalogStats:
    rows = list(await session.scalars(select(Exercise)))
    by_level: dict[str, int] = {}
    by_equipment: dict[str, int] = {}
    for ex in rows:
        by_level[ex.level] = by_level.get(ex.level, 0) + 1
        by_equipment[ex.equipment] = by_equipment.get(ex.equipment, 0) + 1
    return CatalogStats(
        total=len(rows), enabled=sum(ex.enabled for ex in rows), by_level=by_level, by_equipment=by_equipment
    )
