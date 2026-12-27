from bodyscript_core import process, process_data

from .conftest import FIXTURES, SAMPLES
from .test_planning import valid_plan


def test_pdf_to_plan_end_to_end(answers, fake_llm):
    result = process(FIXTURES / "pdf" / "InBody270_sample_1.pdf", answers, llm=fake_llm(valid_plan(answers)))
    assert result["error"] is None
    assert result["flags"] == []
    assert result["nutrition"]["calories_kcal"] == 2014
    assert result["plan"]["attempts"] == 1


def test_bad_answers_stop_before_reading_the_sheet(answers):
    result = process("does-not-matter.pdf", {**answers, "goal": "get_huge"})
    assert "'goal' must be one of" in result["error"]
    assert result["inbody"] is None


def test_flags_block_the_plan(answers, fake_llm):
    llm = fake_llm()  # would fail if called
    result = process_data({**SAMPLES[1], "bmr_kcal": 1900}, answers, llm=llm)
    assert "bmr_kcal" in result["flags"]
    assert result["plan"] is None
    assert llm.prompts == []


def test_ai_failure_keeps_nutrition(answers, fake_llm):
    result = process_data(SAMPLES[1], answers, llm=fake_llm("x", "y", "z"))
    assert result["nutrition"] is not None
    assert result["plan"] is None
    assert "Could not create a safe plan" in result["plan_error"]


def test_unreadable_file_gives_user_message(answers, tmp_path):
    result = process(tmp_path / "missing.pdf", answers)
    assert result["error"] == "The file was not found."
