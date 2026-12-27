import uuid
from pathlib import Path

import pytest

from bodyscript_contracts import ExtractInput, PrepareInput
from bodyscript_core.extraction import InBodyReadError
from bodyscript_kit.storage import LocalStore
from extraction_service.activities import ExtractionActivities
from preprocessing_service.activities import PreprocessingActivities

FIXTURES = Path(__file__).resolve().parents[3] / "packages/core/evaluation/fixtures"


def run_both(store, key):
    scan_id = uuid.uuid4()
    prepared = PreprocessingActivities(store).prepare(PrepareInput(scan_id=scan_id, object_key=key))
    return prepared, ExtractionActivities(store).extract(ExtractInput(scan_id=scan_id, prepared=prepared))


def test_pdf_goes_through_both_services_exactly(tmp_path):
    store = LocalStore(tmp_path)
    store.put("uploads/u/s/original.pdf", (FIXTURES / "pdf/InBody270_sample_3.pdf").read_bytes())
    prepared, result = run_both(store, "uploads/u/s/original.pdf")
    assert prepared.source == "pdf"
    assert prepared.text_key and not prepared.image_keys
    assert result.flags == []
    assert result.values["bmr_kcal"] == 1484
    assert result.values["age"] == 71


@pytest.mark.ocr
def test_photo_images_survive_the_trip_through_storage(tmp_path):
    store = LocalStore(tmp_path)
    store.put("uploads/u/s/original.jpeg", (FIXTURES / "photos/photo_1.jpeg").read_bytes())
    prepared, result = run_both(store, "uploads/u/s/original.jpeg")
    assert prepared.source == "photo"
    assert len(prepared.image_keys) >= 2
    assert result.values["weight_kg"] == 89.7
    assert result.values["bmr_kcal"] == 1624


def test_not_a_sheet_gives_the_users_message(tmp_path):
    store = LocalStore(tmp_path)
    store.put("uploads/u/s/original.pdf", b"not a pdf")
    with pytest.raises(InBodyReadError, match="could not be opened"):
        run_both(store, "uploads/u/s/original.pdf")
