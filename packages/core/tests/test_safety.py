from bodyscript_core.planning.safety import check_plan, food_problems

NUTRITION = {"calories_kcal": 2000, "protein_g": 120}
ANSWERS = {"days_per_week": 1, "diet": "halal", "allergies": ["nuts"]}
ALLOWED = ["Barbell Squat", "Leg Press", "Plank", "Lunges"]


def plan(exercises=None, meals=None):
    return {
        "days": [{"day": 1, "exercises": exercises or [{"name": n, "sets": 3, "reps": "10-12"} for n in ALLOWED]}],
        "meals": meals
        or [
            {"meal": "Breakfast", "food": "Oats with banana", "calories": 1000, "protein_g": 60},
            {"meal": "Dinner", "food": "Chicken with rice", "calories": 1000, "protein_g": 60},
        ],
    }


def test_good_plan_passes():
    assert check_plan(plan(), NUTRITION, ANSWERS, ALLOWED) == []


def test_unknown_exercise_and_too_many_sets_are_caught():
    bad = [
        {"name": "Crazy Backflip Squat", "sets": 3, "reps": "10"},
        {"name": "Leg Press", "sets": 10, "reps": "10"},
        {"name": "Plank", "sets": 3, "reps": "30 sec"},
        {"name": "Lunges", "sets": 3, "reps": "10"},
    ]
    problems = check_plan(plan(exercises=bad), NUTRITION, ANSWERS, ALLOWED)
    assert any("not on the allowed list" in p for p in problems)
    assert any("2 to 5 sets" in p for p in problems)


def test_calorie_and_protein_targets_are_enforced():
    meals = [{"meal": "Lunch", "food": "Rice", "calories": 900, "protein_g": 20}]
    problems = check_plan(plan(meals=meals), NUTRITION, ANSWERS, ALLOWED)
    assert any("kcal" in p for p in problems)
    assert any("protein" in p for p in problems)


def test_allergy_and_diet_words():
    assert food_problems("Oatmeal with almonds", ANSWERS)
    assert food_problems("Grilled pork chop", ANSWERS)
    assert food_problems("Peanut butter toast", ANSWERS)  # nut allergy counts nut butters
    assert food_problems("Eggplant stew", {"allergies": ["eggs"]}) == []
    assert food_problems("Oats with almond milk", {"allergies": ["dairy"]}) == []


def test_wrong_shape_is_reported_not_crashed():
    assert check_plan({"days": "nope"}, NUTRITION, ANSWERS, ALLOWED)
    assert check_plan([], NUTRITION, ANSWERS, ALLOWED)


def test_soy_milk_counts_for_a_soy_allergy_but_not_for_dairy():
    food = "Oats with 200 ml soy milk"
    assert food_problems(food, {"allergies": ["soy"]})
    assert not food_problems(food, {"allergies": ["dairy"]})
