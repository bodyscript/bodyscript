"""Rule checks every AI plan must pass before it reaches a user."""

import re

# Words that must NOT appear in the food text for each allergy
ALLERGY_WORDS = {
    "nuts": [
        "nut",
        "nuts",
        "almond",
        "almonds",
        "walnut",
        "walnuts",
        "peanut",
        "peanuts",
        "cashew",
        "cashews",
        "pistachio",
        "pistachios",
        "hazelnut",
        "hazelnuts",
        "pecan",
        "pecans",
    ],
    "dairy": ["milk", "yogurt", "yoghurt", "cheese", "whey", "butter", "cream", "kefir", "casein"],
    "eggs": ["egg", "eggs"],
    "gluten": ["wheat", "bread", "pasta", "barley", "rye", "couscous", "bulgur", "flour", "tortilla"],
    "fish": ["fish", "salmon", "tuna", "cod", "sardine", "sardines", "mackerel", "tilapia"],
    "shellfish": ["shrimp", "prawn", "prawns", "crab", "lobster", "mussel", "mussels", "oyster", "oysters"],
    "soy": ["soy", "tofu", "tempeh", "edamame"],
}

MEAT_WORDS = ["chicken", "beef", "turkey", "pork", "lamb", "bacon", "ham", "steak", "sausage", "veal", "meat"]
PORK_WORDS = ["pork", "bacon", "ham", "prosciutto", "salami", "lard", "gelatin"]
ALCOHOL_WORDS = ["wine", "beer", "alcohol", "rum", "vodka"]

# Words that must NOT appear for each diet
DIET_WORDS = {
    "vegetarian": MEAT_WORDS + ALLERGY_WORDS["fish"] + ALLERGY_WORDS["shellfish"],
    "vegan": MEAT_WORDS
    + ALLERGY_WORDS["fish"]
    + ALLERGY_WORDS["shellfish"]
    + ALLERGY_WORDS["dairy"]
    + ALLERGY_WORDS["eggs"]
    + ["honey"],
    "pescatarian": MEAT_WORDS,
    "halal": PORK_WORDS + ALCOHOL_WORDS,
}

# Plant "milks" and nut butters are not dairy; eggplant is not egg
NOT_REALLY = [
    "almond milk",
    "oat milk",
    "soy milk",
    "coconut milk",
    "rice milk",
    "peanut butter",
    "almond butter",
    "cashew butter",
    "eggplant",
]


def found_words(food, words, skip_safe=True):
    """Return the forbidden words that appear in the food text."""
    text = food.lower()
    if skip_safe:
        for safe in NOT_REALLY:
            text = text.replace(safe, " ")
    return [w for w in words if re.search(r"\b" + re.escape(w) + r"\b", text)]


def food_problems(food, answers):
    """Check one meal against the user's allergies and diet."""
    problems = []
    for allergy in answers.get("allergies", []):
        words = ALLERGY_WORDS.get(allergy, [allergy])
        # "peanut butter" and "almond milk" DO count for a nut allergy, and "soy milk" for soy: check the full text
        hits = found_words(food, words, skip_safe=(allergy not in ("nuts", "soy")))
        if hits:
            problems.append(f"Meal contains {', '.join(hits)} but the user is allergic to {allergy}.")

    diet = answers.get("diet", "none")
    if diet in DIET_WORDS:
        hits = found_words(food, DIET_WORDS[diet])
        if hits:
            problems.append(f"Meal contains {', '.join(hits)}, which is not allowed in a {diet} diet.")
    return problems


def plan_format_problems(plan):
    """Check that the AI answer has the shape we need, before reading it."""
    if not isinstance(plan, dict):
        return ["The plan must be a JSON object with 'days' and 'meals'."]
    problems = []
    days, meals = plan.get("days"), plan.get("meals")
    if not isinstance(days, list) or not days:
        problems.append("The plan must have a non-empty 'days' list.")
    else:
        for day in days:
            if not isinstance(day, dict) or not isinstance(day.get("exercises"), list):
                problems.append("Every day must have an 'exercises' list.")
                break
            for ex in day["exercises"]:
                if (
                    not isinstance(ex, dict)
                    or not isinstance(ex.get("name"), str)
                    or not isinstance(ex.get("sets"), (int, float))
                    or "reps" not in ex
                ):
                    problems.append("Every exercise needs 'name' (text), 'sets' (number) and 'reps'.")
                    break
    if not isinstance(meals, list) or not meals:
        problems.append("The plan must have a non-empty 'meals' list.")
    else:
        for meal in meals:
            if (
                not isinstance(meal, dict)
                or not isinstance(meal.get("food"), str)
                or not isinstance(meal.get("calories"), (int, float))
                or not isinstance(meal.get("protein_g", 0), (int, float))
            ):
                problems.append("Every meal needs 'meal', 'food' (text), 'calories' and 'protein_g' (numbers).")
                break
    return problems


def check_plan(plan, nutrition, answers, allowed):
    problems = plan_format_problems(plan)
    if problems:
        return problems  # can't check the rest if the shape is wrong

    # 1. Right number of days
    if len(plan["days"]) != answers["days_per_week"]:
        problems.append(f"Plan must have exactly {answers['days_per_week']} days.")

    for day in plan["days"]:
        exercises = day["exercises"]

        # 2. 4 to 6 exercises per day
        if len(exercises) < 4 or len(exercises) > 6:
            problems.append(f"Day {day.get('day', '?')} must have 4 to 6 exercises.")

        for ex in exercises:
            # 3. Only approved exercises
            if ex["name"] not in allowed:
                problems.append(f"'{ex['name']}' is not on the allowed list.")

            # 4. Safe number of sets
            if ex["sets"] < 2 or ex["sets"] > 5:
                problems.append(f"'{ex['name']}' must have 2 to 5 sets.")

    # 5. Meals close to the calorie target (±10%)
    total = sum(meal["calories"] for meal in plan["meals"])
    target = nutrition["calories_kcal"]
    if abs(total - target) > target * 0.10:
        problems.append(f"Meals add up to {total} kcal, but the target is {target} kcal.")

    # 6. Meals close to the protein target (±15%)
    if "protein_g" in nutrition:
        protein = sum(meal.get("protein_g", 0) for meal in plan["meals"])
        p_target = nutrition["protein_g"]
        if abs(protein - p_target) > p_target * 0.15:
            problems.append(f"Meals have {protein} g protein, but the target is {p_target} g.")

    # 7. Allergies and diet
    for meal in plan["meals"]:
        for p in food_problems(meal["food"], answers):
            problems.append(f"{meal.get('meal', 'A meal')}: {p}")

    return problems
