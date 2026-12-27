import json
import uuid
from pathlib import Path

from bodyscript_kit.limits import MemoryCounter

from .conftest import ANSWERS

SAMPLE = Path(__file__).resolve().parents[3] / "packages/core/evaluation/fixtures/pdf/InBody270_sample_1.pdf"
VALUES = {
    "height_cm": 174,
    "weight_kg": 89.7,
    "bfm_kg": 31.6,
    "smm_kg": 29.9,
    "pbf_percent": 35.2,
    "ffm_kg": 58.1,
    "bmr_kcal": 1624,
    "age": 58,
    "gender": "Male",
}


def upload(client, keys, name="sheet.pdf", data=None, answers=ANSWERS, user="user-1"):
    return client.post(
        "/v1/scans",
        headers=keys.headers(user),
        files={"file": (name, data if data is not None else SAMPLE.read_bytes(), "application/pdf")},
        data={"answers": json.dumps(answers)},
    )


def test_upload_stores_file_and_starts_workflow(client, keys, temporal, store):
    response = upload(client, keys)
    assert response.status_code == 202, response.text
    scan = response.json()
    assert scan["status"] == "uploaded"
    assert scan["answers"]["goal"] == "lose_fat"

    workflow_id, arg, queue = temporal.started[0]
    assert workflow_id == f"scan-{scan['id']}"
    assert queue == "scan"
    assert store.get(arg.object_key) == SAMPLE.read_bytes()
    assert arg.object_key.startswith("uploads/user-1/")


def test_upload_passes_on_the_ai_permission(client, keys, temporal):
    for sent, expected in ((None, True), ("true", True), ("false", False)):
        response = client.post(
            "/v1/scans",
            headers=keys.headers(),
            files={"file": ("sheet.pdf", SAMPLE.read_bytes(), "application/pdf")},
            data={"answers": json.dumps(ANSWERS)} | ({"ai_plan": sent} if sent else {}),
        )
        assert response.status_code == 202, response.text
        assert temporal.started[-1][1].ai_plan is expected


def test_upload_rejects_bad_input(client, keys, temporal):
    assert upload(client, keys, name="notes.txt").status_code == 415
    assert upload(client, keys, data=b"").status_code == 422
    bad = upload(client, keys, answers={**ANSWERS, "goal": "get_huge"})
    assert bad.status_code == 422
    assert "'goal' must be one of" in bad.json()["detail"]
    assert client.post("/v1/scans", files={"file": ("a.pdf", b"x")}, data={"answers": "{}"}).status_code == 401
    assert temporal.started == []


def test_users_only_see_their_own_scans(client, keys):
    scan_id = upload(client, keys, user="alice").json()["id"]
    assert client.get(f"/v1/scans/{scan_id}", headers=keys.headers("alice")).status_code == 200
    assert client.get(f"/v1/scans/{scan_id}", headers=keys.headers("bob")).status_code == 404
    assert client.get(f"/v1/scans/{scan_id}", headers=keys.headers("boss", ("admin",))).status_code == 200
    assert len(client.get("/v1/scans", headers=keys.headers("alice")).json()) == 1
    assert client.get("/v1/scans", headers=keys.headers("bob")).json() == []
    assert client.get(f"/v1/scans/{uuid.uuid4()}", headers=keys.headers("alice")).status_code == 404


def test_confirm_checks_values_then_signals(client, keys, temporal, set_scan):
    scan_id = upload(client, keys).json()["id"]
    assert (
        client.post(f"/v1/scans/{scan_id}/confirm", json={"values": VALUES}, headers=keys.headers()).status_code == 409
    )

    set_scan(uuid.UUID(scan_id), status="needs_confirmation", values={**VALUES, "bmr_kcal": 1900}, flags=["bmr_kcal"])
    still_wrong = client.post(f"/v1/scans/{scan_id}/confirm", json={"values": {"age": 58}}, headers=keys.headers())
    assert still_wrong.status_code == 422
    assert still_wrong.json()["detail"]["flags"] == ["bmr_kcal"]

    fixed = client.post(f"/v1/scans/{scan_id}/confirm", json={"values": {"bmr_kcal": 1624}}, headers=keys.headers())
    assert fixed.status_code == 202
    assert fixed.json()["status"] == "calculating"
    workflow_id, signal, values = temporal.signals[0]
    assert (workflow_id, signal) == (f"scan-{scan_id}", "confirm_values")
    assert values["bmr_kcal"] == 1624


def test_delete_removes_file_and_stops_workflow(client, keys, temporal, store, publisher):
    scan = upload(client, keys).json()
    key = temporal.started[0][1].object_key
    assert client.delete(f"/v1/scans/{scan['id']}", headers=keys.headers()).status_code == 204
    assert temporal.terminated == [f"scan-{scan['id']}"]
    assert (publisher.events[-1].type, publisher.events[-1].data) == ("scan.deleted", {"scan_id": scan["id"]})
    assert client.get(f"/v1/scans/{scan['id']}", headers=keys.headers()).status_code == 404
    try:
        store.get(key)
        raise AssertionError("file should be gone")
    except KeyError:
        pass


def test_admin_stats_need_the_admin_role(client, keys):
    upload(client, keys)
    assert client.get("/v1/admin/scans/stats", headers=keys.headers()).status_code == 403
    stats = client.get("/v1/admin/scans/stats", headers=keys.headers("boss", ("admin",))).json()
    daily = stats.pop("daily")
    assert stats == {"total": 1, "by_status": {"uploaded": 1}, "last_7_days": 1}
    assert len(daily) == 30
    assert list(daily.values())[-1] == 1  # today's upload is the last day


def test_admin_scan_list_has_no_body_values(client, keys):
    upload(client, keys)
    upload(client, keys, user="someone-else")
    admin = keys.headers("boss", ("admin",))
    assert client.get("/v1/admin/scans", headers=keys.headers()).status_code == 403

    page = client.get("/v1/admin/scans", headers=admin).json()
    assert page["total"] == 2
    item = page["items"][0]
    assert item["file_type"] in {"photo", "pdf"}
    assert not {"values", "weight_kg", "pbf_percent", "smm_kg", "answers", "plan"} & item.keys()  # D39

    mine = client.get("/v1/admin/scans", headers=admin, params={"user_id": "someone-else"}).json()
    assert mine["total"] == 1
    assert client.get("/v1/admin/scans", headers=admin, params={"status": "failed"}).json()["total"] == 0


def test_uploads_are_limited_per_account(client, keys, temporal):
    client.app.state.counter = MemoryCounter()
    client.app.state.settings.uploads_per_10_minutes = 2
    assert [upload(client, keys).status_code for _ in range(3)] == [202, 202, 429]
    refused = upload(client, keys)
    assert int(refused.headers["retry-after"]) > 0
    assert "wait a few minutes" in refused.json()["detail"]
    assert upload(client, keys, user="user-2").status_code == 202
    assert len(temporal.started) == 3  # nothing was started for the refused ones


def test_a_file_we_refuse_does_not_use_up_the_limit(client, keys):
    client.app.state.counter = MemoryCounter()
    client.app.state.settings.uploads_per_10_minutes = 1
    assert upload(client, keys, name="notes.txt").status_code == 415
    assert upload(client, keys).status_code == 202


def test_uploads_wait_when_everything_is_busy(client, keys, set_scan):
    client.app.state.settings.max_scans_in_progress = 1
    first = upload(client, keys).json()["id"]
    busy = upload(client, keys, user="user-2")
    assert busy.status_code == 503 and busy.headers["retry-after"] == "120"
    # one waiting for its owner is not work in progress
    set_scan(uuid.UUID(first), status="needs_confirmation")
    assert upload(client, keys, user="user-2").status_code == 202


TYPED = {"height_cm": 174, "weight_kg": "89,7", "pbf_percent": 35.2, "smm_kg": 29.9, "age": 58, "gender": "Male"}


def enter(client, keys, user="user-1", values=TYPED, answers=ANSWERS, **more):
    return client.post(
        "/v1/scans/manual", headers=keys.headers(user), json={"values": values, "answers": answers, **more}
    )


def test_values_entered_by_hand_start_the_plan_without_a_sheet(client, keys, temporal):
    response = enter(client, keys, ai_plan=False)
    assert response.status_code == 202, response.text
    scan = response.json()
    assert (scan["status"], scan["source"], scan["flags"]) == ("calculating", "manual", [])
    # the same numbers the sheet prints
    assert {k: scan["values"][k] for k in ("weight_kg", "bfm_kg", "ffm_kg")} == {
        "weight_kg": 89.7,
        "bfm_kg": 31.6,
        "ffm_kg": 58.1,
    }
    assert abs(scan["values"]["bmr_kcal"] - VALUES["bmr_kcal"]) <= 2

    workflow_id, arg, _ = temporal.started[0]
    assert workflow_id == f"scan-{scan['id']}"
    assert arg.values["ffm_kg"] == 58.1
    assert arg.ai_plan is False


def test_values_entered_by_hand_are_checked(client, keys, temporal):
    def flags(**changes):
        response = enter(client, keys, values={**TYPED, **changes})
        assert response.status_code == 422, response.text
        return response.json()["detail"]["flags"]

    assert flags(age=None) == ["age"]
    assert flags(weight_kg="nan") == ["weight_kg"]
    assert flags(height_cm=1.74) == ["height_cm"]
    assert flags(gender="x") == ["gender"]
    assert flags(smm_kg=60) == ["smm_kg"]  # more muscle than fat-free mass
    assert flags(weight_kg=30, pbf_percent=3) == ["weight_kg", "pbf_percent"]
    assert enter(client, keys, answers={**ANSWERS, "goal": "get_huge"}).status_code == 422
    assert client.post("/v1/scans/manual", json={"values": TYPED, "answers": ANSWERS}).status_code == 401
    assert temporal.started == []


def test_values_entered_by_hand_share_the_limit_and_can_be_deleted(client, keys):
    client.app.state.counter = MemoryCounter()
    client.app.state.settings.uploads_per_10_minutes = 2
    scan_id = enter(client, keys).json()["id"]
    assert upload(client, keys).status_code == 202
    assert enter(client, keys).status_code == 429
    assert client.get(f"/v1/scans/{scan_id}", headers=keys.headers("bob")).status_code == 404
    items = client.get("/v1/admin/scans", headers=keys.headers("boss", ("admin",))).json()["items"]
    assert {item["file_type"] for item in items} == {"manual", "pdf"}
    assert client.delete(f"/v1/scans/{scan_id}", headers=keys.headers()).status_code == 204
    assert client.get(f"/v1/scans/{scan_id}", headers=keys.headers()).status_code == 404
