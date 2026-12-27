"""Progress analytics and plan adaptation (decision D20). Pure functions, so every rule is testable.

Adaptation changes the next plan's calories by at most 5% per scan and 10% in total, and the
nutrition step still never goes below BMR. Codes (not sentences) go to the apps, which translate them.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from bodyscript_contracts import Adaptation

STEP = 5
LIMIT = 10
MIN_DAYS = 10  # changes over a few days are mostly water, not fat or muscle
MAX_DAYS = 180  # older scans say little about the current plan
FIELDS = ("weight_kg", "bfm_kg", "smm_kg", "pbf_percent")


class Point(Protocol):
    """Anything with these read-only fields: a stored Measurement, or a plain object in tests."""

    @property
    def measured_at(self) -> datetime: ...

    @property
    def goal(self) -> str: ...

    @property
    def weight_kg(self) -> float: ...

    @property
    def bfm_kg(self) -> float: ...

    @property
    def smm_kg(self) -> float: ...

    @property
    def pbf_percent(self) -> float: ...

    @property
    def adjustment_percent(self) -> int: ...


@dataclass(frozen=True)
class Snapshot:
    """A plain copy of a stored measurement, so the rules don't depend on the database layer."""

    measured_at: datetime
    goal: str
    weight_kg: float
    bfm_kg: float
    smm_kg: float
    pbf_percent: float
    adjustment_percent: int


def snapshots(rows: Sequence[Any]) -> list[Snapshot]:
    return [Snapshot(**{name: getattr(row, name) for name in Snapshot.__dataclass_fields__}) for row in rows]


@dataclass
class Rule:
    step: int
    reason: str


def _utc(moment: datetime) -> datetime:
    """SQLite drops time zones; PostgreSQL keeps them. Treat stored times as UTC either way."""
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _days(a: datetime, b: datetime) -> int:
    return (_utc(b) - _utc(a)).days


def _change(a: Point, b: Point) -> dict[str, float]:
    return {f: round(getattr(b, f) - getattr(a, f), 1) for f in FIELDS}


def _rule(goal: str, a: Point, b: Point) -> Rule:
    weeks = _days(a.measured_at, b.measured_at) / 7
    fat_per_week = (b.bfm_kg - a.bfm_kg) / weeks
    muscle = b.smm_kg - a.smm_kg
    weight = b.weight_kg - a.weight_kg

    if goal == "lose_fat":
        if fat_per_week >= 0:
            return Rule(-STEP, "fat_not_dropping")
        if muscle < -0.5:
            return Rule(+STEP, "losing_muscle")
        if fat_per_week < -1.0:
            return Rule(+STEP, "losing_too_fast")
    elif goal == "gain_muscle":
        if muscle <= 0:
            return Rule(+STEP, "muscle_not_growing")
        if fat_per_week > 0.5:
            return Rule(-STEP, "gaining_fat_too_fast")
    elif abs(weight) > 1.5:  # maintain
        return Rule(-STEP if weight > 0 else +STEP, "weight_rising" if weight > 0 else "weight_falling")
    return Rule(0, "on_track")


def adaptation(history: Sequence[Point], goal: str, now: datetime) -> Adaptation:
    """How to change the next plan's calories, from the last two scans."""
    if len(history) < 2:
        return Adaptation(adjustment_percent=0, reason="not_enough_data")
    a, b = history[-2], history[-1]
    if _days(b.measured_at, now) > MAX_DAYS:
        return Adaptation(adjustment_percent=0, reason="too_old")
    if b.goal != goal or a.goal != b.goal:
        return Adaptation(adjustment_percent=0, reason="goal_changed")
    if _days(a.measured_at, b.measured_at) < MIN_DAYS:
        return Adaptation(adjustment_percent=b.adjustment_percent, reason="too_soon")
    rule = _rule(goal, a, b)
    total = max(-LIMIT, min(LIMIT, b.adjustment_percent + rule.step))
    return Adaptation(adjustment_percent=total, reason=rule.reason)


def insights(history: Sequence[Point]) -> list[dict]:
    """Short facts for the app's progress screen, as codes with numbers."""
    if not history:
        return []
    if len(history) == 1:
        return [{"code": "first_scan"}]
    a, b = history[-2], history[-1]
    change = _change(a, b)
    found = []
    if change["bfm_kg"] <= -0.5:
        found.append({"code": "fat_down", "value": change["bfm_kg"]})
    elif change["bfm_kg"] >= 0.5:
        found.append({"code": "fat_up", "value": change["bfm_kg"]})
    if change["smm_kg"] >= 0.3:
        found.append({"code": "muscle_up", "value": change["smm_kg"]})
    elif change["smm_kg"] <= -0.3:
        found.append({"code": "muscle_down", "value": change["smm_kg"]})
    if not found:
        found.append({"code": "stable"})
    return found


def changes(history: Sequence[Point]) -> tuple[dict[str, float] | None, dict[str, float] | None]:
    """(since the previous scan, since the first scan)"""
    if len(history) < 2:
        return None, None
    return _change(history[-2], history[-1]), _change(history[0], history[-1])
