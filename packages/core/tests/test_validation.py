from bodyscript_core.validation import clean_answers, clean_inbody, validate

from .conftest import SAMPLES


def test_answers_are_tidied():
    clean, errors = clean_answers(
        {
            "activity": " Moderate ",
            "goal": "Lose-Fat",
            "experience": "beginner",
            "equipment": "GYM",
            "days_per_week": "3",
            "allergies": "nuts, Dairy",
            "injuries": "",
        }
    )
    assert errors == []
    assert clean["activity"] == "moderate"
    assert clean["goal"] == "lose_fat"
    assert clean["days_per_week"] == 3
    assert clean["allergies"] == ["nuts", "dairy"]
    assert clean["diet"] == "none"
    assert clean["injuries"] == "none"


def test_bad_answers_give_user_messages():
    _, errors = clean_answers(
        {
            "activity": "lazy",
            "goal": "lose_fat",
            "experience": "beginner",
            "equipment": "gym",
            "days_per_week": 9,
            "allergies": ["peanutbutter"],
        }
    )
    assert any("'activity' must be one of" in e for e in errors)
    assert any("'days_per_week'" in e for e in errors)
    assert any("Unknown allergy" in e for e in errors)


def test_inbody_text_values_become_numbers():
    clean = clean_inbody({"weight_kg": "89,7", "bmr_kcal": "1624.4", "gender": " male", "age": ""})
    assert clean["weight_kg"] == 89.7
    assert clean["bmr_kcal"] == 1624
    assert clean["gender"] == "Male"
    assert clean["age"] is None
    assert clean["segmental_lean"] == {}
    assert clean["weak_parts"] == []


def test_consistent_sheet_has_no_flags():
    for values in SAMPLES.values():
        assert validate(clean_inbody(values)) == []


def test_broken_values_are_flagged_once():
    values = clean_inbody({**SAMPLES[1], "pbf_percent": 80.0})  # out of range AND breaks fat ÷ weight
    flags = validate(values)
    assert flags.count("pbf_percent") == 1


def test_bmr_must_match_lean_mass():
    flags = validate(clean_inbody({**SAMPLES[1], "bmr_kcal": 1900}))
    assert "bmr_kcal" in flags


def test_missing_values_are_flagged():
    values = clean_inbody({**SAMPLES[1], "age": None})
    assert "age" in validate(values)


def test_long_injury_text_is_refused():
    answers = {
        "activity": "moderate",
        "goal": "lose_fat",
        "experience": "beginner",
        "equipment": "gym",
        "days_per_week": 3,
        "injuries": "knee " * 60,
    }
    _, errors = clean_answers(answers)
    assert any("injuries" in error for error in errors)
