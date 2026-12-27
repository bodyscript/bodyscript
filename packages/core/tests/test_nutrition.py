import pytest

from bodyscript_core.nutrition import calculate_calories, calculate_macros, calculate_tdee, nutrition_targets


def test_tdee_and_calories_match_the_original_example():
    tdee = calculate_tdee(1624, "moderate")
    assert tdee == 2517
    assert calculate_calories(tdee, "lose_fat") == 2014


def test_macros_use_lean_mass_for_protein():
    assert calculate_macros(2014, 58.1) == {"protein_g": 128, "fat_g": 56, "carbs_g": 250}


@pytest.mark.parametrize("goal", ["lose_fat", "maintain", "gain_muscle"])
def test_calories_never_drop_below_bmr(goal):
    targets = nutrition_targets(1886, 70.2, "sedentary", goal)
    assert targets["calories_kcal"] >= 1886


def test_carbs_never_negative():
    # a very lean, heavy user on a small calorie budget
    assert calculate_macros(1000, 95)["carbs_g"] == 0  # 209 g protein + 25% fat already exceed 1000 kcal


def test_unknown_activity_is_rejected():
    with pytest.raises(KeyError):
        calculate_tdee(1600, "couch")


def test_adjustment_changes_calories_within_limits():
    base = nutrition_targets(1624, 58.1, "moderate", "lose_fat")
    assert base["adjustment_percent"] == 0
    assert base["calories_kcal"] == 2014
    lower = nutrition_targets(1624, 58.1, "moderate", "lose_fat", adjustment_percent=-5)
    assert lower["calories_kcal"] == round(2014 * 0.95)
    capped = nutrition_targets(1624, 58.1, "moderate", "lose_fat", adjustment_percent=-40)
    assert capped["adjustment_percent"] == -10


def test_adjustment_never_goes_below_bmr():
    targets = nutrition_targets(1886, 70.2, "sedentary", "lose_fat", adjustment_percent=-10)
    assert targets["calories_kcal"] == 1886
