import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from bodyscript_contracts import AdaptationInput, Event, EventType
from bodyscript_kit import ServiceSettings
from bodyscript_kit.db import Database
from bodyscript_kit.testing import TestKeys
from progress_service.activities import ProgressActivities
from progress_service.main import build_app
from progress_service.store import EventHandler

keys = TestKeys()


def completed(user, days_ago, bfm, smm=30.0, goal="lose_fat", scan_id=None, adjustment=0):
    when = datetime.now(UTC) - timedelta(days=days_ago)
    return Event(
        type=EventType.SCAN_COMPLETED,
        source="scan",
        subject=user,
        data={
            "scan_id": str(scan_id or uuid.uuid4()),
            "status": "completed",
            "has_plan": True,
            "measured_at": when.isoformat(),
            "goal": goal,
            "values": {
                "weight_kg": 80.0,
                "bfm_kg": bfm,
                "smm_kg": smm,
                "pbf_percent": 25.0,
                "ffm_kg": 60.0,
                "bmr_kcal": 1700,
            },
            "calories_kcal": 2100,
            "adjustment_percent": adjustment,
        },
    )


@pytest.fixture
def db(tmp_path):
    return Database(f"sqlite+aiosqlite:///{tmp_path}/p.db")


@pytest.fixture
def client(db):
    app = build_app(ServiceSettings(), db=db, verifier=keys.verifier())
    with TestClient(app) as c:
        c.portal.call(db.create_all)
        yield c


def test_events_build_the_progress_view(client, db):
    handle = EventHandler(db.sessions)
    second = uuid.uuid4()
    client.portal.call(handle, completed("u1", 30, bfm=20.0))
    client.portal.call(handle, completed("u1", 2, bfm=20.6, scan_id=second))
    client.portal.call(handle, completed("u1", 2, bfm=20.6, scan_id=second))  # delivered twice: stored once
    client.portal.call(handle, completed("other", 2, bfm=10.0))

    me = client.get("/v1/progress/me", headers=keys.headers("u1")).json()
    assert len(me["measurements"]) == 2
    assert me["change_since_previous"]["bfm_kg"] == 0.6
    assert me["insights"] == [{"code": "fat_up", "value": 0.6}]
    assert me["next_adjustment"] == {"adjustment_percent": -5, "reason": "fat_not_dropping"}

    client.portal.call(
        handle, Event(type=EventType.SCAN_DELETED, source="scan", subject="u1", data={"scan_id": str(second)})
    )
    me = client.get("/v1/progress/me", headers=keys.headers("u1")).json()
    assert len(me["measurements"]) == 1
    assert me["next_adjustment"]["reason"] == "not_enough_data"

    stats = client.get("/v1/admin/progress/stats", headers=keys.headers("a", ("admin",))).json()
    assert stats == {"users": 2, "measurements": 2, "users_with_progress": 0}
    assert client.delete("/v1/progress/me", headers=keys.headers("u1")).status_code == 204
    assert client.get("/v1/progress/me", headers=keys.headers("u1")).json()["measurements"] == []


def test_new_user_and_incomplete_events(client, db):
    me = client.get("/v1/progress/me", headers=keys.headers("new")).json()
    assert me == {
        "measurements": [],
        "change_since_previous": None,
        "change_since_first": None,
        "insights": [],
        "next_adjustment": None,
    }
    event = completed("u2", 1, bfm=20)
    event.data["values"]["smm_kg"] = None
    client.portal.call(EventHandler(db.sessions), event)
    assert client.get("/v1/progress/me", headers=keys.headers("u2")).json()["measurements"] == []


async def test_adaptation_activity(db):
    await db.create_all()
    handle = EventHandler(db.sessions)
    await handle(completed("u1", 30, bfm=20.0))
    await handle(completed("u1", 2, bfm=20.5))
    result = await ProgressActivities(db.sessions).get_adaptation(AdaptationInput(user_id="u1", goal="lose_fat"))
    assert (result.adjustment_percent, result.reason) == (-5, "fat_not_dropping")
    await db.dispose()


def test_account_deletion_forgets_only_that_user(client, db):
    handle = EventHandler(db.sessions)
    client.portal.call(handle, completed("u1", 30, bfm=20.0))
    client.portal.call(handle, completed("other", 2, bfm=10.0))
    client.portal.call(handle, Event(type=EventType.ACCOUNT_DELETED, source="profile", subject="u1"))
    assert client.get("/v1/progress/me", headers=keys.headers("u1")).json()["measurements"] == []
    assert len(client.get("/v1/progress/me", headers=keys.headers("other")).json()["measurements"]) == 1
