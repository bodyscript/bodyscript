import pytest
from fastapi.testclient import TestClient

from bodyscript_contracts import ExercisesInput
from bodyscript_core.planning import load_exercises
from bodyscript_kit import ServiceSettings
from bodyscript_kit.db import Database
from bodyscript_kit.testing import TestKeys
from catalog_service.activities import CatalogActivities
from catalog_service.main import build_app
from catalog_service.models import Exercise
from catalog_service.seed import bundled_exercises

keys = TestKeys()
ADMIN = ("user", "admin")


async def seed(db: Database) -> None:
    await db.create_all()
    async with db.sessions() as session:
        session.add_all(Exercise(**ex) for ex in bundled_exercises())
        await session.commit()


@pytest.fixture
def db(tmp_path):
    return Database(f"sqlite+aiosqlite:///{tmp_path}/c.db")


@pytest.fixture
def client(db):
    app = build_app(ServiceSettings(), db=db, verifier=keys.verifier())
    with TestClient(app) as c:
        c.portal.call(seed, db)
        yield c


def test_seed_has_the_whole_catalog():
    exercises = bundled_exercises()
    assert len(exercises) == 504
    assert len({ex["name"] for ex in exercises}) == 504  # names are unique, plans rely on that


def test_search_and_filters(client):
    page = client.get("/v1/catalog/exercises", params={"q": "squat", "limit": 5}, headers=keys.headers()).json()
    assert page["total"] > 5
    assert len(page["items"]) == 5
    assert all("squat" in ex["name"].lower() for ex in page["items"])
    home = client.get("/v1/catalog/exercises", params={"home_ok": True, "limit": 200}, headers=keys.headers()).json()
    assert all(ex["home_ok"] for ex in home["items"])
    legs = client.get("/v1/catalog/exercises", params={"muscle": "quadriceps"}, headers=keys.headers()).json()
    assert all("quadriceps" in ex["muscles"] for ex in legs["items"])
    assert "quadriceps" in client.get("/v1/catalog/muscles", headers=keys.headers()).json()
    assert client.get("/v1/catalog/exercises").status_code == 401


def test_admin_can_disable_and_users_stop_seeing_it(client):
    first = client.get("/v1/catalog/exercises", params={"limit": 1}, headers=keys.headers()).json()["items"][0]
    path = f"/v1/admin/catalog/exercises/{first['id']}"
    assert client.patch(path, json={"enabled": False}, headers=keys.headers()).status_code == 403
    edited = client.patch(
        path, json={"enabled": False, "instructions": ["Keep your back straight."]}, headers=keys.headers("boss", ADMIN)
    )
    assert edited.status_code == 200
    assert edited.json()["instructions"] == ["Keep your back straight."]
    assert client.get(f"/v1/catalog/exercises/{first['id']}", headers=keys.headers()).status_code == 404
    hidden = client.get(
        "/v1/catalog/exercises", params={"include_disabled": True, "limit": 200}, headers=keys.headers("boss", ADMIN)
    ).json()
    assert hidden["total"] == 504
    stats = client.get("/v1/admin/catalog/stats", headers=keys.headers("boss", ADMIN)).json()
    assert (stats["total"], stats["enabled"]) == (504, 503)


def test_bad_edits_are_rejected(client):
    first = client.get("/v1/catalog/exercises", params={"limit": 1}, headers=keys.headers()).json()["items"][0]
    path = f"/v1/admin/catalog/exercises/{first['id']}"
    assert client.patch(path, json={"level": "expert"}, headers=keys.headers("b", ADMIN)).status_code == 422
    assert client.patch(path, json={"instructions": []}, headers=keys.headers("b", ADMIN)).status_code == 422
    assert (
        client.patch("/v1/admin/catalog/exercises/nope", json={}, headers=keys.headers("b", ADMIN)).status_code == 404
    )


async def test_allowed_list_matches_the_core_rule_and_respects_edits(db):
    await seed(db)
    acts = CatalogActivities(db.sessions)
    for equipment in ("gym", "home"):
        for experience in ("beginner", "intermediate"):
            got = await acts.allowed_exercises(ExercisesInput(equipment=equipment, experience=experience))
            assert got == sorted(load_exercises(equipment, experience))
    async with db.sessions() as session:
        leg_press = (await session.scalars(Exercise.__table__.select().where(Exercise.name == "Leg Press"))).first()
        assert leg_press is not None
        ex = await session.get(Exercise, leg_press)
        ex.enabled = False
        await session.commit()
    got = await acts.allowed_exercises(ExercisesInput(equipment="gym", experience="beginner"))
    assert "Leg Press" not in got
    await db.dispose()
