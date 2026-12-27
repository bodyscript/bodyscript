"""Build the prompt, ask the AI for a plan, and keep only plans that pass the safety checks."""

import json
import logging
from functools import cache
from importlib import resources

from ..llm import LLMClient, default_client
from .safety import check_plan

log = logging.getLogger(__name__)


@cache
def exercise_catalog() -> tuple[dict, ...]:
    """The 504 approved exercises (from the public-domain Free Exercise DB)."""
    text = resources.files("bodyscript_core.data").joinpath("exercises.json").read_text()
    return tuple(json.loads(text))


def load_exercises(equipment: str, experience: str) -> list[str]:
    """Names of the exercises this user may get, by equipment and experience level."""
    allowed_levels = ["beginner"]
    if experience != "beginner":
        allowed_levels.append("intermediate")

    result = []
    for ex in exercise_catalog():
        if ex["level"] not in allowed_levels:
            continue
        if equipment == "home" and not ex["home_ok"]:
            continue
        result.append(ex["name"])
    return result


def build_prompt(nutrition: dict, answers: dict, inbody: dict, allowed: list[str] | None = None) -> str:
    exercises = allowed if allowed is not None else load_exercises(answers["equipment"], answers["experience"])

    prompt = f"""
You are a certified personal trainer and nutrition coach.
Create a {answers["days_per_week"]}-day weekly gym plan and a 1-day meal plan.

USER:
- Goal: {answers["goal"]}
- Experience: {answers["experience"]}
- Equipment: {answers["equipment"]}
- Injuries: {answers["injuries"]}
- Diet: {answers.get("diet", "none")}
- Allergies: {", ".join(answers.get("allergies", [])) or "none"}

BODY (from the user's InBody scan):
- Gender: {inbody["gender"]}
- Age: {inbody["age"]}
- Weight: {inbody["weight_kg"]} kg
- Body fat: {inbody["pbf_percent"]} %
- Skeletal muscle mass: {inbody["smm_kg"]} kg
- Weak body parts (muscle below normal on InBody): {", ".join(inbody.get("weak_parts", [])) or "none"}

NUTRITION TARGETS (already calculated, do NOT change them):
- Calories: {nutrition["calories_kcal"]} kcal
- Protein: {nutrition["protein_g"]} g
- Fat: {nutrition["fat_g"]} g
- Carbs: {nutrition["carbs_g"]} g

TRAINING RULES:
- Use ONLY exercises from the list below, with the exact same names.
- Train each main muscle group about 2 times per week.
- Put compound exercises before isolation exercises.
- Beginners: 3 sets of 10-12 reps. Others: 3-4 sets of 6-12 reps.
- 4 to 6 exercises per day.
- Avoid exercises that stress the injured area.
- Adapt the plan to the body data. For age 50+, prefer joint-friendly and machine exercises.
- If body fat is high (men above 25%, women above 32%), add 15-20 minutes of low-impact cardio at the end of each day in the "cardio" field.
- For holds like Plank, use seconds (for example "30-45 sec"), not reps.
- If there are weak body parts, add 1-2 extra exercises per week for them.

MEAL RULES:
- Follow the user's diet strictly. NEVER use any food the user is allergic to.
- Give the protein (in grams) of each meal in "protein_g". Total protein must be close to the target.
- Use common, simple foods with amounts in grams.

ALLOWED EXERCISES:
{", ".join(exercises)}

Answer ONLY with JSON in this format:
{{
  "days": [
    {{"day": 1, "focus": "...", "cardio": "...", "exercises": [
      {{"name": "...", "sets": 3, "reps": "10-12"}}
    ]}}
  ],
  "meals": [
    {{"meal": "Breakfast", "food": "...", "calories": 0, "protein_g": 0}}
  ]
}}
"""
    return prompt


def add_exercise_details(plan: dict) -> dict:
    """Add the 2 pictures and the step-by-step instructions to each exercise."""
    details = {ex["name"]: ex for ex in exercise_catalog()}
    for day in plan["days"]:
        for ex in day["exercises"]:
            info = details.get(ex["name"], {})
            ex["images"] = info.get("images", [])
            ex["instructions"] = info.get("instructions", [])
    return plan


class PlanGenerationError(RuntimeError):
    """No safe plan could be made. The message is safe to show to the user."""


def generate_plan(
    nutrition: dict,
    answers: dict,
    inbody: dict,
    llm: LLMClient | None = None,
    max_tries: int = 3,
    allowed: list[str] | None = None,
) -> dict:
    """Ask the AI for a plan; send the safety problems back and retry, up to max_tries.

    `allowed` is the exercise list from the catalog service; without it the bundled list is used.
    """
    llm = llm or default_client()
    if not allowed:
        allowed = load_exercises(answers["equipment"], answers["experience"])
    prompt = build_prompt(nutrition, answers, inbody, allowed)

    for attempt in range(1, max_tries + 1):
        answer, model = llm.generate(prompt, as_json=True)
        try:
            plan = json.loads(answer)
            problems = check_plan(plan, nutrition, answers, allowed)
        except (TypeError, ValueError):
            plan = None
            problems = ["The answer was not valid JSON in the required format. Answer ONLY with that JSON."]

        if not problems and plan is not None:
            log.info("plan passed the safety check on attempt %d (%s)", attempt, model)
            plan["attempts"] = attempt
            plan["model"] = model
            return add_exercise_details(plan)

        log.info("plan attempt %d failed the safety check: %s", attempt, problems)
        prompt += "\n\nYour last plan had these problems. Fix them:\n- " + "\n- ".join(problems)

    raise PlanGenerationError(f"Could not create a safe plan after {max_tries} tries. Please try again.")
