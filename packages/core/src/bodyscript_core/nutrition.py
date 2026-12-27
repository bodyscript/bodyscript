"""Daily energy and macro targets from the BMR measured on the InBody sheet."""

ACTIVITY = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}

GOAL = {
    "lose_fat": 0.8,
    "maintain": 1.0,
    "gain_muscle": 1.1,
}

PROTEIN_G_PER_KG_FFM = 2.2
FAT_SHARE = 0.25


def calculate_tdee(bmr: float, activity_level: str) -> int:
    """Total daily energy expenditure: BMR times the activity factor."""
    return round(bmr * ACTIVITY[activity_level])


def calculate_calories(tdee: float, goal: str) -> int:
    """Daily calorie target for the user's goal."""
    return round(tdee * GOAL[goal])


def calculate_macros(calories: float, ffm_kg: float) -> dict[str, int]:
    """Protein from lean mass, 25% of calories from fat, carbs fill the rest."""
    protein_g = round(ffm_kg * PROTEIN_G_PER_KG_FFM)
    protein_cal = protein_g * 4

    fat_cal = calories * FAT_SHARE
    fat_g = round(fat_cal / 9)

    carbs_cal = calories - protein_cal - fat_cal
    carbs_g = max(0, round(carbs_cal / 4))

    return {"protein_g": protein_g, "fat_g": fat_g, "carbs_g": carbs_g}


MAX_ADJUSTMENT_PERCENT = 10


def nutrition_targets(
    bmr_kcal: float, ffm_kg: float, activity: str, goal: str, adjustment_percent: int = 0
) -> dict[str, int]:
    """Everything the plan needs: TDEE, calories (never below BMR) and macros.

    `adjustment_percent` comes from progress tracking (decision D20): a small, capped change when
    earlier scans show the plan is not working. It can never push calories below BMR.
    """
    adjustment = max(-MAX_ADJUSTMENT_PERCENT, min(MAX_ADJUSTMENT_PERCENT, adjustment_percent))
    tdee = calculate_tdee(bmr_kcal, activity)
    calories = round(calculate_calories(tdee, goal) * (1 + adjustment / 100))
    calories = max(calories, round(bmr_kcal))  # safety: never below BMR
    return {
        "tdee_kcal": tdee,
        "calories_kcal": calories,
        "adjustment_percent": adjustment,
        **calculate_macros(calories, ffm_kg),
    }
