"""The whole data pipeline in one call: sheet -> values -> checks -> nutrition -> plan.

The services run these steps separately (as Temporal activities); this module keeps the
original one-call API for scripts, evaluation and tests.
"""

import json
import sys

from .extraction import InBodyReadError, read_inbody
from .llm import LLMClient
from .nutrition import nutrition_targets
from .planning import generate_plan
from .validation import clean_answers, clean_inbody, validate


def empty_result(answers: dict, error: str) -> dict:
    """Result used when we cannot continue. `error` is a message for the user."""
    return {
        "inbody": None,
        "flags": [],
        "answers": answers,
        "nutrition": None,
        "plan": None,
        "plan_error": None,
        "error": error,
    }


def process_data(data: dict, answers: dict, llm: LLMClient | None = None, make_plan: bool = True) -> dict:
    """Run everything from InBody values (e.g. after the user fixed flagged values)."""
    answers, answer_errors = clean_answers(answers)
    if answer_errors:
        return empty_result(answers, " ".join(answer_errors))

    data = clean_inbody(data)
    flags = validate(data)

    nutrition = None
    if data["bmr_kcal"] is not None and data["ffm_kg"] is not None:
        nutrition = nutrition_targets(data["bmr_kcal"], data["ffm_kg"], answers["activity"], answers["goal"])

    # The AI plan needs confirmed values, and a failure must never crash the whole result
    plan, plan_error = None, None
    if make_plan and nutrition is not None and not flags:
        try:
            plan = generate_plan(nutrition, answers, data, llm=llm)
        except Exception as error:
            plan_error = str(error)

    return {
        "inbody": data,
        "flags": flags,
        "answers": answers,
        "nutrition": nutrition,
        "plan": plan,
        "plan_error": plan_error,
        "error": None,
    }


def process(path, answers: dict, llm: LLMClient | None = None, make_plan: bool = True) -> dict:
    """Run everything from an uploaded InBody PDF or photo."""
    clean, answer_errors = clean_answers(answers)
    if answer_errors:
        # check the answers first, so the user doesn't wait for OCR just to see this error
        return empty_result(clean, " ".join(answer_errors))
    try:
        data = read_inbody(path)
    except InBodyReadError as error:
        return empty_result(clean, str(error))
    return process_data(data, clean, llm=llm, make_plan=make_plan)


if __name__ == "__main__":  # python -m bodyscript_core.pipeline sheet.pdf
    example_answers = {
        "activity": "moderate",
        "goal": "lose_fat",
        "experience": "beginner",
        "equipment": "gym",
        "days_per_week": 3,
        "injuries": "none",
        "diet": "halal",
        "allergies": ["nuts"],
    }
    result = process(sys.argv[1], example_answers, make_plan="--no-plan" not in sys.argv)
    print(json.dumps(result, indent=2, ensure_ascii=False))
