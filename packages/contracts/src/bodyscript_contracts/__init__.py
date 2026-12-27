"""Shared contracts. Changing a field here changes the API between services: add fields, don't rename."""

from .events import EVENTS_EXCHANGE, Event, EventType
from .queues import TaskQueue
from .results import Answers, InBodyValues, NutritionTargets, Plan, PlanDay, PlanExercise, PlanMeal
from .scan import (
    Adaptation,
    AdaptationInput,
    ExercisesInput,
    ExtractInput,
    ExtractResult,
    NutritionInput,
    PlanInput,
    PlanResult,
    PrepareInput,
    PrepareResult,
    ScanInput,
    ScanStatus,
    ScanUpdate,
)

__all__ = [
    "EVENTS_EXCHANGE",
    "Adaptation",
    "AdaptationInput",
    "Answers",
    "Event",
    "EventType",
    "ExercisesInput",
    "ExtractInput",
    "ExtractResult",
    "InBodyValues",
    "NutritionInput",
    "NutritionTargets",
    "Plan",
    "PlanDay",
    "PlanExercise",
    "PlanInput",
    "PlanMeal",
    "PlanResult",
    "PrepareInput",
    "PrepareResult",
    "ScanInput",
    "ScanStatus",
    "ScanUpdate",
    "TaskQueue",
]
