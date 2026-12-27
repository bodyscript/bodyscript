from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

EVENTS_EXCHANGE = "bodyscript.events"  # RabbitMQ topic exchange; the routing key is the event type


class EventType(StrEnum):
    SCAN_NEEDS_CONFIRMATION = "scan.needs_confirmation"
    SCAN_COMPLETED = "scan.completed"
    SCAN_FAILED = "scan.failed"
    SCAN_DELETED = "scan.deleted"
    PROFILE_UPDATED = "profile.updated"
    ACCOUNT_DELETED = "account.deleted"  # every service forgets what it knows about the subject


# scan.completed carries the measurement, so progress and notifications never call the scan service:
#   {"scan_id", "status", "has_plan", "measured_at", "goal", "values": {weight_kg, bfm_kg, smm_kg,
#    pbf_percent, ffm_kg, bmr_kcal}, "calories_kcal", "adjustment_percent"}


class Event(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    type: EventType
    source: str
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    subject: str  # who the event is about, e.g. the user id
    data: dict[str, Any] = Field(default_factory=dict)
