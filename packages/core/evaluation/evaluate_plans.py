import csv
import json
import time
from pathlib import Path

from bodyscript_core import process_data

FOLDER = Path(__file__).parent

# 5 test people: body data from the 5 sample PDFs + different answers
PEOPLE = [
    {
        "name": "sample_1: man, 58, high fat",
        "inbody": {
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
        "answers": {
            "activity": "moderate",
            "goal": "lose_fat",
            "experience": "beginner",
            "equipment": "gym",
            "days_per_week": 3,
            "injuries": "none",
        },
    },
    {
        "name": "sample_2: woman, 47, high fat, home",
        "inbody": {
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
        "answers": {
            "activity": "light",
            "goal": "lose_fat",
            "experience": "beginner",
            "equipment": "home",
            "days_per_week": 3,
            "injuries": "none",
        },
    },
    {
        "name": "sample_3: man, 71, knee pain",
        "inbody": {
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
        "answers": {
            "activity": "sedentary",
            "goal": "maintain",
            "experience": "beginner",
            "equipment": "gym",
            "days_per_week": 2,
            "injuries": "knee pain",
        },
    },
    {
        "name": "sample_4: woman, 33, medium fat",
        "inbody": {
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
        "answers": {
            "activity": "moderate",
            "goal": "maintain",
            "experience": "intermediate",
            "equipment": "gym",
            "days_per_week": 4,
            "injuries": "none",
        },
    },
    {
        "name": "sample_5: man, 26, lean",
        "inbody": {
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
        "answers": {
            "activity": "active",
            "goal": "gain_muscle",
            "experience": "intermediate",
            "equipment": "gym",
            "days_per_week": 5,
            "injuries": "none",
        },
    },
]


def high_fat(inbody):
    if inbody["gender"] == "Male":
        return inbody["pbf_percent"] > 25
    return inbody["pbf_percent"] > 32


def count_cardio_days(plan):
    days = 0
    for day in plan["days"]:
        cardio = str(day.get("cardio", "")).strip().lower()
        if cardio and cardio not in ["none", "no", "-", "n/a"]:
            days += 1
    return days


rows = []
full_plans = []
for person in PEOPLE:
    print("\n🧪 Testing:", person["name"])
    start = time.time()
    result = process_data(person["inbody"], person["answers"])
    seconds = round(time.time() - start, 1)

    plan = result["plan"]
    if plan is None:
        rows.append(
            {
                "person": person["name"],
                "passed": False,
                "attempts": "-",
                "model": "-",
                "seconds": seconds,
                "cardio_expected": high_fat(person["inbody"]),
                "cardio_days": "-",
                "error": result["error"] or result["plan_error"],
            }
        )
        continue

    full_plans.append(
        {"person": person["name"], "answers": person["answers"], "nutrition": result["nutrition"], "plan": plan}
    )
    rows.append(
        {
            "person": person["name"],
            "passed": True,
            "attempts": plan["attempts"],
            "model": plan["model"],
            "seconds": seconds,
            "cardio_expected": high_fat(person["inbody"]),
            "cardio_days": count_cardio_days(plan),
            "error": "",
        }
    )

with open(FOLDER / "results" / "plans.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

with open(FOLDER / "results" / "plans.json", "w") as f:
    json.dump(full_plans, f, indent=2)

print("\n📊 RESULTS")
for r in rows:
    print(r)

passed = sum(1 for r in rows if r["passed"])
print(f"\nPassed safety check: {passed} / {len(rows)}")
print("Saved results/plans.csv and results/plans.json")
