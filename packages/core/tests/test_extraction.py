import numpy as np
import pytest

from bodyscript_core.extraction import InBodyReadError, read_inbody
from bodyscript_core.extraction.preprocess import enlarge

from .conftest import FIXTURES, SAMPLES


@pytest.mark.parametrize("number", sorted(SAMPLES))
def test_sample_pdfs_read_exactly(number):
    result = read_inbody(FIXTURES / "pdf" / f"InBody270_sample_{number}.pdf")
    for field, expected in SAMPLES[number].items():
        assert result[field] == expected, field


def test_segmental_analysis_finds_weak_legs():
    result = read_inbody(FIXTURES / "pdf" / "InBody270_sample_1.pdf")
    assert result["weak_parts"] == ["legs"]
    assert result["segmental_lean"]["left_leg"] < 90


def test_missing_file_and_wrong_type_give_user_messages(tmp_path):
    with pytest.raises(InBodyReadError, match="not found"):
        read_inbody(tmp_path / "nope.pdf")
    other = tmp_path / "notes.txt"
    other.write_text("hello")
    with pytest.raises(InBodyReadError, match="PDF or a photo"):
        read_inbody(other)


@pytest.mark.ocr
def test_clear_photo_reads_all_values():
    result = read_inbody(FIXTURES / "photos" / "photo_1.jpeg")
    for field, expected in SAMPLES[1].items():
        assert result[field] == expected, field


def test_stages_give_the_same_result_as_read_inbody():
    from bodyscript_core.extraction import prepare_sheet, sheet_texts, values_from_texts

    path = FIXTURES / "pdf" / "InBody270_sample_2.pdf"
    prepared = prepare_sheet(path)
    assert prepared.source == "pdf"
    assert not prepared.from_photo
    assert values_from_texts(sheet_texts(prepared), prepared.from_photo) == read_inbody(path)


@pytest.mark.ocr
def test_photo_is_prepared_as_images():
    from bodyscript_core.extraction import prepare_sheet

    prepared = prepare_sheet(FIXTURES / "photos" / "photo_1.jpeg")
    assert prepared.source == "photo"
    assert prepared.text is None
    assert len(prepared.images) >= 2


def test_an_unlabeled_number_is_not_guessed_as_body_fat():
    # a photo of a screen: the weight was read, but only a loose table number (body water) near the fat mass
    from bodyscript_core.extraction import values_from_texts
    from bodyscript_core.validation import validate

    text = "174cm\nWeight (kg) 89.7\nBasal Metabolic Rate 1624\n42.0 ( 37.5~45.8 )"
    values = values_from_texts([text], from_photo=True)
    assert values["bfm_kg"] != 42.0
    assert values["pbf_percent"] != 46.8

    values = values_from_texts(["Weight (kg) 89.7\nSkeletal Muscle Mass 29.9\n42.0 ( 37.5~45.8 )"], from_photo=True)
    assert values["weight_kg"] == 89.7
    assert values["bfm_kg"] is None
    assert values["pbf_percent"] is None
    assert {"bfm_kg", "pbf_percent"} <= set(validate(values))


def test_an_unlabeled_number_is_used_when_the_body_math_confirms_it():
    from bodyscript_core.extraction import values_from_texts

    values = values_from_texts(
        ["Weight (kg) 89.7\nPercent Body Fat 35.2\n42.0 ( 37.5~45.8 )\n31.6 ( 8.0~16.0 )"], from_photo=True
    )
    assert values["bfm_kg"] == 31.6


def test_small_photos_grow_and_phone_photos_do_not():
    assert enlarge(np.zeros((1920, 1440), np.uint8), 3, 5760).shape == (5760, 4320)
    assert enlarge(np.zeros((4000, 3000), np.uint8), 3, 5760).shape == (5760, 4320)
    assert enlarge(np.zeros((4000, 3000), np.uint8), 2, 3840).shape == (3840, 2880)
