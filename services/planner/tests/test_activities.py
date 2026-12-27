import json
import uuid

import pytest
from temporalio.exceptions import ApplicationError

from bodyscript_contracts import NutritionInput, PlanInput
from bodyscript_core.llm import LLMUnavailableError
from bodyscript_core.planning import load_exercises
from nutrition_service.activities import calculate
from planner_service.activities import NOT_NOW, PlannerActivities

ANSWERS = {
    "activity": "moderate",
    "goal": "lose_fat",
    "experience": "beginner",
    "equipment": "gym",
    "days_per_week": 1,
    "injuries": "none",
    "diet": "none",
    "allergies": [],
}
VALUES = {
    "weight_kg": 89.7,
    "bmr_kcal": 1624,
    "ffm_kg": 58.1,
    "pbf_percent": 35.2,
    "smm_kg": 29.9,
    "age": 58,
    "gender": "Male",
    "weak_parts": [],
}


class Fixed:
    def __init__(self, answer=None, error=None):
        self.answer, self.error = answer, error

    def generate(self, prompt, *, as_json=False):
        if self.error:
            raise self.error
        return json.dumps(self.answer), "fake"


def job():
    nutrition = calculate(NutritionInput(values=VALUES, answers=ANSWERS))
    return PlanInput(scan_id=uuid.uuid4(), values=VALUES, answers=ANSWERS, nutrition=nutrition)


def test_nutrition_activity_matches_the_known_example():
    assert calculate(NutritionInput(values=VALUES, answers=ANSWERS)) == {
        "tdee_kcal": 2517,
        "calories_kcal": 2014,
        "adjustment_percent": 0,
        "protein_g": 128,
        "fat_g": 56,
        "carbs_g": 250,
    }
    lower = calculate(NutritionInput(values=VALUES, answers=ANSWERS, adjustment_percent=-5))
    assert lower["calories_kcal"] == 1913


def test_safe_plan_is_returned():
    names = load_exercises("gym", "beginner")[:4]
    plan = {
        "days": [
            {
                "day": 1,
                "focus": "Full",
                "cardio": "",
                "exercises": [{"name": n, "sets": 3, "reps": "10"} for n in names],
            }
        ],
        "meals": [{"meal": "Lunch", "food": "Chicken and rice", "calories": 2014, "protein_g": 128}],
    }
    result = PlannerActivities(Fixed(plan)).generate(job())
    assert result.error is None
    assert result.plan["attempts"] == 1


def test_catalog_list_reaches_the_ai():
    seen = []

    class Recording(Fixed):
        def generate(self, prompt, *, as_json=False):
            seen.append(prompt)
            return super().generate(prompt, as_json=as_json)

    allowed = load_exercises("gym", "beginner")[:6]
    PlannerActivities(Recording({"days": [], "meals": []})).generate(
        job().model_copy(update={"allowed_exercises": allowed})
    )
    assert "ALLOWED EXERCISES:\n" + ", ".join(allowed) in seen[0]


def test_a_busy_ai_is_tried_again_later():
    busy = PlannerActivities(Fixed(error=LLMUnavailableError("All AI models are busy. Please try again later.")))
    with pytest.raises(ApplicationError) as error:
        busy.generate(job())
    assert error.value.type == "AIBusy" and not error.value.non_retryable


def test_ai_problems_become_messages_not_crashes():
    unsafe = PlannerActivities(Fixed({"days": [], "meals": []}))
    assert "after 3 tries" in unsafe.generate(job()).error
    missing_key = PlannerActivities(Fixed(error=RuntimeError("GEMINI_API_KEY is not set")))
    assert missing_key.generate(job()).error == NOT_NOW
