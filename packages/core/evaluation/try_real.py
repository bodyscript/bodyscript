import json
from pathlib import Path

from bodyscript_core import process

answers = {
    "activity": "light",
    "goal": "gain_muscle",
    "experience": "beginner",
    "equipment": "gym",
    "days_per_week": 3,
    "injuries": "none",
    "diet": "none",
    "allergies": [],
}

FOLDER = Path(__file__).parent
result = process(FOLDER / "real" / "real_1.jpeg", answers)

if result["error"]:
    print("Error:", result["error"])
print("InBody:", result["inbody"])
print("Flags:", result["flags"])
print("Nutrition:", result["nutrition"])
if result["plan_error"]:
    print("Plan error:", result["plan_error"])

with open(FOLDER / "real" / "output_real_1.json", "w") as f:
    json.dump(result, f, indent=2, ensure_ascii=False)
print("Saved real/output_real_1.json")
