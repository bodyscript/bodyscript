"""Rebuild bodyscript_core/data/exercises.json from the Free Exercise DB dump.

Usage: uv run python packages/core/scripts/build_exercises.py
"""

import json
from pathlib import Path

CORE = Path(__file__).resolve().parents[1]
SOURCE = CORE / "data" / "exercise_db.json"
TARGET = CORE / "src" / "bodyscript_core" / "data" / "exercises.json"

GOOD_EQUIPMENT = ["barbell", "dumbbell", "body only", "cable", "machine", "kettlebells", "bands", "e-z curl bar"]
HOME_EQUIPMENT = ["body only", "bands"]
IMAGE_URL = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/"


def build(all_exercises: list[dict]) -> list[dict]:
    chosen = []
    for ex in all_exercises:
        if ex["category"] not in ["strength", "cardio"]:
            continue
        if ex["level"] == "expert":
            continue
        if ex["equipment"] not in GOOD_EQUIPMENT:
            continue
        chosen.append(
            {
                "id": ex["id"],
                "name": ex["name"],
                "level": ex["level"],
                "equipment": ex["equipment"],
                "home_ok": ex["equipment"] in HOME_EQUIPMENT,
                "mechanic": ex["mechanic"],
                "muscles": ex["primaryMuscles"],
                "images": [IMAGE_URL + path for path in ex.get("images", [])],
                "instructions": ex.get("instructions", []),
            }
        )
    return chosen


def main() -> None:
    all_exercises = json.loads(SOURCE.read_text())
    chosen = build(all_exercises)
    TARGET.write_text(json.dumps(chosen, indent=2))
    print("All exercises:", len(all_exercises))
    print("Chosen:", len(chosen))


if __name__ == "__main__":
    main()
