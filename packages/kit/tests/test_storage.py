import pytest

from bodyscript_kit.storage import LocalStore, ObjectNotFound


def test_local_store_round_trip_and_delete(tmp_path):
    store = LocalStore(tmp_path)
    store.put("uploads/u1/s1/original.pdf", b"pdf")
    store.put("uploads/u1/s1/other.png", b"png")
    store.put("uploads/u1/s2/original.pdf", b"keep")
    assert store.get("uploads/u1/s1/original.pdf") == b"pdf"

    store.delete_prefix("uploads/u1/s1/")
    with pytest.raises(ObjectNotFound):
        store.get("uploads/u1/s1/original.pdf")
    assert store.get("uploads/u1/s2/original.pdf") == b"keep"


def test_keys_cannot_escape_the_folder(tmp_path):
    with pytest.raises(ValueError):
        LocalStore(tmp_path / "data").put("../secret", b"x")
