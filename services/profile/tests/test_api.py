import pytest
from fastapi.testclient import TestClient

from bodyscript_kit.db import Database
from bodyscript_kit.events import MemoryPublisher
from bodyscript_kit.testing import TestKeys
from profile_service.main import ProfileSettings, build_app

ANSWERS = {
    "activity": "Moderate",
    "goal": "gain_muscle",
    "experience": "beginner",
    "equipment": "home",
    "days_per_week": "4",
    "allergies": "nuts",
}
keys = TestKeys()


@pytest.fixture
def publisher():
    return MemoryPublisher()


@pytest.fixture
def client(tmp_path, publisher):
    db = Database(f"sqlite+aiosqlite:///{tmp_path}/p.db")
    app = build_app(ProfileSettings(), db=db, publisher=publisher, verifier=keys.verifier())
    with TestClient(app) as c:
        c.portal.call(db.create_all)
        yield c


def test_new_user_is_not_onboarded(client):
    me = client.get("/v1/profile/me", headers=keys.headers("new")).json()
    assert me == {
        "user_id": "new",
        "display_name": None,
        "language": "en",
        "answers": None,
        "health_disclaimer_accepted_at": None,
        "ai_consent_at": None,
        "onboarded": False,
    }


def test_onboarding_saves_clean_answers(client, publisher):
    response = client.put(
        "/v1/profile/me",
        headers=keys.headers("u1"),
        json={"answers": ANSWERS, "language": "tr", "accept_health_disclaimer": True},
    )
    assert response.status_code == 200
    me = response.json()
    assert me["onboarded"] is True
    assert me["language"] == "tr"
    assert me["answers"]["activity"] == "moderate"
    assert me["answers"]["days_per_week"] == 4
    assert me["display_name"] == "U1"  # from the token until the user sets one
    assert publisher.events[0].type == "profile.updated"


def test_bad_answers_and_language_are_rejected(client):
    bad = client.put("/v1/profile/me", headers=keys.headers(), json={"answers": {**ANSWERS, "goal": "x"}})
    assert bad.status_code == 422
    assert client.put("/v1/profile/me", headers=keys.headers(), json={"language": "de"}).status_code == 422


def test_options_list_the_choices(client):
    options = client.get("/v1/profile/options").json()
    assert "halal" in options["choices"]["diet"]
    assert "nuts" in options["allergies"]


def test_delete_and_admin_stats(client):
    client.put(
        "/v1/profile/me", headers=keys.headers("u1"), json={"answers": ANSWERS, "accept_health_disclaimer": True}
    )
    client.put("/v1/profile/me", headers=keys.headers("u2"), json={"display_name": "Ayşe"})
    assert client.get("/v1/admin/profiles/stats", headers=keys.headers("u1")).status_code == 403
    stats = client.get("/v1/admin/profiles/stats", headers=keys.headers("a", ("admin",))).json()
    assert stats == {"total": 2, "onboarded": 1, "by_goal": {"gain_muscle": 1}}
    assert client.delete("/v1/profile/me", headers=keys.headers("u1")).status_code == 204
    assert client.get("/v1/profile/me", headers=keys.headers("u1")).json()["onboarded"] is False


def test_ai_consent_can_be_given_and_withdrawn(client):
    def put(body):
        return client.put("/v1/profile/me", headers=keys.headers("u1"), json=body).json()["ai_consent_at"]

    assert put({"language": "en"}) is None  # never assumed
    given = put({"ai_consent": True})
    assert given is not None
    # other changes leave it alone (SQLite drops the time zone)
    assert put({"language": "tr"}).rstrip("Z") == given.rstrip("Z")
    assert put({"ai_consent": False}) is None
