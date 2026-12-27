import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from bodyscript_contracts import Answers, InBodyValues, NutritionTargets, Plan, ScanStatus

MANUAL: Literal["manual"] = "manual"  # the source of a scan whose values were typed in


class ScanSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: ScanStatus
    created_at: datetime
    completed_at: datetime | None = None
    weight_kg: float | None = None
    pbf_percent: float | None = None
    smm_kg: float | None = None


class ScanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: ScanStatus
    filename: str
    source: str | None
    answers: Answers
    values: InBodyValues | None
    flags: list[str]
    nutrition: NutritionTargets | None
    plan: Plan | None
    plan_error: str | None
    error: str | None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class ConfirmIn(BaseModel):
    """The values the user checked. Send every field shown, corrected where needed."""

    values: dict[str, Any]


class ManualScanIn(BaseModel):
    """A result typed in by hand: height_cm, weight_kg, pbf_percent, smm_kg, age and gender. The rest is worked out."""

    values: dict[str, Any]
    answers: dict[str, Any]
    ai_plan: bool = True  # False when the user did not allow AI plans: targets only


class ScanStats(BaseModel):
    total: int
    by_status: dict[str, int]
    last_7_days: int
    daily: dict[str, int] = {}  # uploads per day for the last 30 days, oldest first, days with none included


class AdminScan(BaseModel):
    """What the admin portal sees of a scan: status and timing, never body values or the sheet (D39)."""

    id: uuid.UUID
    user_id: str
    status: ScanStatus
    source: str | None = None
    file_type: Literal["photo", "pdf", "manual"]
    flagged_fields: list[str] = []
    error: str | None = None
    plan_error: str | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None


class AdminScanPage(BaseModel):
    total: int
    items: list[AdminScan]


def file_type(scan) -> Literal["photo", "pdf", "manual"]:
    if scan.source == MANUAL:
        return MANUAL
    return "pdf" if scan.content_type == "application/pdf" else "photo"


def admin_view(scan) -> AdminScan:
    return AdminScan(
        id=scan.id,
        user_id=scan.user_id,
        status=scan.status,
        source=scan.source,
        file_type=file_type(scan),
        flagged_fields=list(scan.flags or []),
        error=scan.error,
        plan_error=scan.plan_error,
        created_at=scan.created_at,
        updated_at=scan.updated_at,
        completed_at=scan.completed_at,
    )


def summary(scan) -> ScanSummary:
    values = scan.values or {}
    return ScanSummary(
        id=scan.id,
        status=scan.status,
        created_at=scan.created_at,
        completed_at=scan.completed_at,
        weight_kg=values.get("weight_kg"),
        pbf_percent=values.get("pbf_percent"),
        smm_kg=values.get("smm_kg"),
    )
