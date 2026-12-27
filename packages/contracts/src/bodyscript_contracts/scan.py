from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ScanStatus(StrEnum):
    UPLOADED = "uploaded"
    PREPROCESSING = "preprocessing"
    EXTRACTING = "extracting"
    NEEDS_CONFIRMATION = "needs_confirmation"
    CALCULATING = "calculating"
    PLANNING = "planning"
    COMPLETED = "completed"  # nutrition is ready; the plan may still have failed (see plan_error)
    FAILED = "failed"  # the sheet could not be read
    EXPIRED = "expired"  # the user never confirmed the values

    @property
    def finished(self) -> bool:
        return self in {ScanStatus.COMPLETED, ScanStatus.FAILED, ScanStatus.EXPIRED}


class ScanInput(BaseModel):
    scan_id: UUID
    user_id: str
    object_key: str
    answers: dict[str, Any]
    always_confirm: bool = False  # ask the user to confirm even when every check passed
    ai_plan: bool = True  # False: the user did not allow sending their data to the AI service, so targets only
    values: dict[str, Any] | None = None  # entered by hand and already checked: there is no sheet to read


class PrepareInput(BaseModel):
    scan_id: UUID
    object_key: str


class PrepareResult(BaseModel):
    source: str  # "pdf", "scanned_pdf" or "photo"
    text_key: str | None = None
    image_keys: list[str] = Field(default_factory=list)


class ExtractInput(BaseModel):
    scan_id: UUID
    prepared: PrepareResult


class ExtractResult(BaseModel):
    values: dict[str, Any]
    flags: list[str]


class NutritionInput(BaseModel):
    values: dict[str, Any]
    answers: dict[str, Any]
    adjustment_percent: int = 0


class ExercisesInput(BaseModel):
    equipment: str
    experience: str


class AdaptationInput(BaseModel):
    user_id: str
    goal: str


class Adaptation(BaseModel):
    """How much to change calories, from how earlier plans worked (decision D20)."""

    adjustment_percent: int = 0
    reason: str = "not_enough_data"  # a code the apps translate


class PlanInput(BaseModel):
    scan_id: UUID
    values: dict[str, Any]
    answers: dict[str, Any]
    nutrition: dict[str, Any]
    allowed_exercises: list[str] | None = None  # from the catalog; None means the bundled list


class PlanResult(BaseModel):
    plan: dict[str, Any] | None = None
    error: str | None = None


class ScanUpdate(BaseModel):
    """What the workflow tells the scan service to save. Unset fields are left as they are."""

    scan_id: UUID
    status: ScanStatus
    source: str | None = None
    values: dict[str, Any] | None = None
    flags: list[str] | None = None
    nutrition: dict[str, Any] | None = None
    plan: dict[str, Any] | None = None
    plan_error: str | None = None
    error: str | None = None
