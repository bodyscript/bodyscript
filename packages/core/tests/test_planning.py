import pytest

from bodyscript_core.planning import PlanGenerationError, build_prompt, generate_plan, load_exercises

NUTRITION = {"calories_kcal": 2014, "protein_g": 128, "fat_g": 56, "carbs_g": 250}


def valid_plan(answers):
    names = load_exercises(answers["equipment"], answers["experience"])[:4]
    return {
        "days": [
            {
                "day": d,
                "focus": "Full body",
                "cardio": "",
                "exercises": [{"name": n, "sets": 3, "reps": "10-12"} for n in names],
            }
            for d in range(1, answers["days_per_week"] + 1)
        ],
        "meals": [
            {"meal": "Breakfast", "food": "Oats with banana and honey", "calories": 700, "protein_g": 40},
            {"meal": "Lunch", "food": "Chicken breast with rice", "calories": 700, "protein_g": 50},
            {"meal": "Dinner", "food": "Lentil soup with bread", "calories": 614, "protein_g": 38},
        ],
    }


def test_catalog_filters_by_equipment_and_level():
    gym = load_exercises("gym", "intermediate")
    home = load_exercises("home", "beginner")
    assert len(gym) > len(home) > 0
    assert set(home) <= set(gym)


def test_prompt_contains_targets_and_allowed_exercises(answers, sample_inbody):
    prompt = build_prompt(NUTRITION, answers, sample_inbody)
    assert "2014 kcal" in prompt
    assert "Weak body parts (muscle below normal on InBody): legs" in prompt
    assert load_exercises("gym", "beginner")[0] in prompt


def test_valid_plan_is_accepted_and_enriched(answers, sample_inbody, fake_llm):
    llm = fake_llm(valid_plan(answers))
    plan = generate_plan(NUTRITION, answers, sample_inbody, llm=llm)
    assert plan["attempts"] == 1
    assert plan["model"] == "fake-model"
    first = plan["days"][0]["exercises"][0]
    assert first["images"] and first["instructions"]


def test_problems_are_sent_back_and_retried(answers, sample_inbody, fake_llm):
    bad = valid_plan(answers)
    bad["meals"][1]["food"] = "Pork chop with rice"  # breaks the halal diet
    llm = fake_llm("not json", bad, valid_plan(answers))
    plan = generate_plan(NUTRITION, answers, sample_inbody, llm=llm)
    assert plan["attempts"] == 3
    assert "not valid JSON" in llm.prompts[1]
    assert "halal" in llm.prompts[2]


def test_gives_up_after_max_tries(answers, sample_inbody, fake_llm):
    llm = fake_llm("x", "y", "z")
    with pytest.raises(PlanGenerationError, match="after 3 tries"):
        generate_plan(NUTRITION, answers, sample_inbody, llm=llm)


def test_catalog_list_replaces_the_bundled_one(answers, sample_inbody, fake_llm):
    allowed = ["Leg Press", "Plank", "Bodyweight Squat", "Pushups"]
    prompt = build_prompt(NUTRITION, answers, sample_inbody, allowed)
    assert "ALLOWED EXERCISES:\nLeg Press, Plank, Bodyweight Squat, Pushups" in prompt
    plan = valid_plan(answers)  # uses bundled names, which are not in the catalog's list
    llm = fake_llm(plan, plan, plan)
    with pytest.raises(PlanGenerationError):
        generate_plan(NUTRITION, answers, sample_inbody, llm=llm, allowed=allowed)
    assert "not on the allowed list" in llm.prompts[1]
