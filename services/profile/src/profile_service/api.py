from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from bodyscript_contracts import Answers, Event, EventType
from bodyscript_core.validation import ALLERGY_CHOICES, ANSWER_CHOICES, clean_answers
from bodyscript_kit.auth import CurrentUser, require_role
from bodyscript_kit.db import Session, utcnow

from .models import Profile

router = APIRouter(prefix="/v1/profile", tags=["profile"])
admin = APIRouter(prefix="/v1/admin/profiles", tags=["admin"])


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    display_name: str | None = None
    language: Literal["en", "tr"] = "en"
    answers: Answers | None = None
    health_disclaimer_accepted_at: datetime | None = None
    ai_consent_at: datetime | None = None
    onboarded: bool = False


class ProfileIn(BaseModel):
    display_name: str | None = Field(default=None, max_length=100)
    language: Literal["en", "tr"] | None = None
    answers: dict[str, Any] | None = None
    accept_health_disclaimer: bool | None = None
    ai_consent: bool | None = Field(default=None, description="Allow (true) or stop (false) AI plans")


class Options(BaseModel):
    """Questionnaire choices, so the apps never hard-code them."""

    choices: dict[str, list[str]]
    allergies: list[str]
    days_per_week: tuple[int, int] = (2, 6)
    languages: list[str] = ["en", "tr"]


def out(profile: Profile | None, user_id: str) -> ProfileOut:
    if profile is None:
        return ProfileOut(user_id=user_id)
    result = ProfileOut.model_validate(profile)
    result.onboarded = profile.answers is not None and profile.health_disclaimer_accepted_at is not None
    return result


@router.get("/options", response_model=Options)
async def options() -> Options:
    return Options(choices=ANSWER_CHOICES, allergies=ALLERGY_CHOICES)


@router.get("/me", response_model=ProfileOut)
async def my_profile(session: Session, user: CurrentUser) -> ProfileOut:
    return out(await session.get(Profile, user.id), user.id)


@router.put("/me", response_model=ProfileOut)
async def update_profile(body: ProfileIn, request: Request, session: Session, user: CurrentUser) -> ProfileOut:
    profile = await session.get(Profile, user.id)
    if profile is None:
        profile = Profile(user_id=user.id, display_name=user.name, language="en")
        session.add(profile)

    if body.answers is not None:
        clean, errors = clean_answers(body.answers)
        if errors:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, " ".join(errors))
        profile.answers = clean
    if body.display_name is not None:
        profile.display_name = body.display_name.strip() or None
    if body.language is not None:
        profile.language = body.language
    if body.accept_health_disclaimer and profile.health_disclaimer_accepted_at is None:
        profile.health_disclaimer_accepted_at = utcnow()
    if body.ai_consent is False:
        profile.ai_consent_at = None
    elif body.ai_consent and profile.ai_consent_at is None:
        profile.ai_consent_at = utcnow()
    await session.commit()

    await request.app.state.publisher.publish(
        Event(type=EventType.PROFILE_UPDATED, source="profile", subject=user.id, data={"language": profile.language})
    )
    return out(profile, user.id)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(session: Session, user: CurrentUser) -> None:
    profile = await session.get(Profile, user.id)
    if profile is not None:
        await session.delete(profile)
        await session.commit()


class ProfileStats(BaseModel):
    total: int
    onboarded: int
    by_goal: dict[str, int]


@admin.get("/stats", response_model=ProfileStats, dependencies=[require_role("admin")])
async def profile_stats(session: Session) -> ProfileStats:
    profiles = list(await session.scalars(select(Profile)))
    by_goal: dict[str, int] = {}
    for p in profiles:
        if p.answers:
            by_goal[p.answers["goal"]] = by_goal.get(p.answers["goal"], 0) + 1
    onboarded = sum(1 for p in profiles if p.answers and p.health_disclaimer_accepted_at)
    total = await session.scalar(select(func.count()).select_from(Profile)) or 0
    return ProfileStats(total=total, onboarded=onboarded, by_goal=by_goal)
