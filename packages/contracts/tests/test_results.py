import json
from pathlib import Path

from bodyscript_contracts import Answers, InBodyValues, NutritionTargets, Plan

EXAMPLE = Path(__file__).resolve().parents[2] / "core/evaluation/results/example_output.json"


def test_a_real_pipeline_output_fits_the_public_types():
    result = json.loads(EXAMPLE.read_text())
    plan = Plan.model_validate(result["plan"])
    assert plan.days[0].exercises[0].images
    assert InBodyValues.model_validate(result["inbody"]).weak_parts == ["legs"]
    assert NutritionTargets.model_validate(result["nutrition"]).adjustment_percent == 0
    assert Answers.model_validate(result["answers"]).goal
