import json
import shutil
import subprocess
from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parents[1] / "evaluation" / "fixtures"

# Ground truth for the five synthetic sample sheets (same numbers as evaluation/evaluate_plans.py)
SAMPLES = {
    1: {
        "height_cm": 174,
        "weight_kg": 89.7,
        "bfm_kg": 31.6,
        "smm_kg": 29.9,
        "pbf_percent": 35.2,
        "ffm_kg": 58.1,
        "bmr_kcal": 1624,
        "age": 58,
        "gender": "Male",
    },
    2: {
        "height_cm": 161,
        "weight_kg": 93.4,
        "bfm_kg": 42.6,
        "smm_kg": 27.4,
        "pbf_percent": 45.6,
        "ffm_kg": 50.8,
        "bmr_kcal": 1467,
        "age": 47,
        "gender": "Female",
    },
    3: {
        "height_cm": 170,
        "weight_kg": 72.6,
        "bfm_kg": 21.0,
        "smm_kg": 27.3,
        "pbf_percent": 28.9,
        "ffm_kg": 51.6,
        "bmr_kcal": 1484,
        "age": 71,
        "gender": "Male",
    },
    4: {
        "height_cm": 163,
        "weight_kg": 60.8,
        "bfm_kg": 18.5,
        "smm_kg": 22.6,
        "pbf_percent": 30.4,
        "ffm_kg": 42.3,
        "bmr_kcal": 1283,
        "age": 33,
        "gender": "Female",
    },
    5: {
        "height_cm": 178,
        "weight_kg": 80.5,
        "bfm_kg": 10.3,
        "smm_kg": 40.4,
        "pbf_percent": 12.8,
        "ffm_kg": 70.2,
        "bmr_kcal": 1886,
        "age": 26,
        "gender": "Male",
    },
}


def tesseract_ready() -> bool:
    if not shutil.which("tesseract"):
        return False
    langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split()
    return "eng" in langs and "tur" in langs


def pytest_collection_modifyitems(config, items):
    if tesseract_ready():
        return
    skip = pytest.mark.skip(reason="Tesseract with eng+tur language data is not installed")
    for item in items:
        if "ocr" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def answers():
    return {
        "activity": "moderate",
        "goal": "lose_fat",
        "experience": "beginner",
        "equipment": "gym",
        "days_per_week": 3,
        "injuries": "none",
        "diet": "halal",
        "allergies": ["nuts"],
    }


@pytest.fixture
def sample_inbody():
    return {**SAMPLES[1], "segmental_lean": {}, "weak_parts": ["legs"]}


class FakeLLM:
    """Stands in for a real model: returns the queued answers in order."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.prompts: list[str] = []

    def generate(self, prompt, *, as_json=False):
        self.prompts.append(prompt)
        answer = self.answers.pop(0)
        return (answer if isinstance(answer, str) else json.dumps(answer)), "fake-model"


@pytest.fixture
def fake_llm():
    return FakeLLM
