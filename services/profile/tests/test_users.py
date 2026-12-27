from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from bodyscript_kit.db import Database
from bodyscript_kit.events import MemoryPublisher
from bodyscript_kit.testing import TestKeys
from profile_service.directory import Account, DirectoryError, MemoryDirectory
from profile_service.main import ProfileSettings, build_app

keys = TestKeys()
ADMIN = keys.headers("admin-1", ("admin",))
CREATED = datetime(2026, 12, 1, tzinfo=UTC)


@pytest.fixture
def directory():
    return MemoryDirectory(
        [
            Account("admin-1", "admin@bodyscript.local", "Admin", True, CREATED, is_admin=True),
            Account("u1", "ayse@example.com", "Ayşe", True, CREATED),
            Account("u2", "mehmet@example.com", None, False, CREATED),
        ]
    )


@pytest.fixture
def client(tmp_path, directory):
    db = Database(f"sqlite+aiosqlite:///{tmp_path}/p.db")
    app = build_app(
        ProfileSettings(), db=db, publisher=MemoryPublisher(), verifier=keys.verifier(), directory=directory
    )
    with TestClient(app) as c:
        c.portal.call(db.create_all)
        yield c


def test_only_admins_see_users(client):
    assert client.get("/v1/admin/users", headers=keys.headers("u1")).status_code == 403


def test_list_joins_accounts_with_profiles(client):
    client.put(
        "/v1/profile/me",
        headers=keys.headers("u1"),
        json={
            "language": "tr",
            "accept_health_disclaimer": True,
            "answers": {
                "activity": "moderate",
                "goal": "lose_fat",
                "experience": "beginner",
                "equipment": "gym",
                "days_per_week": 3,
            },
        },
    )
    page = client.get("/v1/admin/users", headers=ADMIN).json()
    assert page["total"] == 3
    ayse = next(user for user in page["items"] if user["id"] == "u1")
    assert ayse["onboarded"] is True
    assert ayse["language"] == "tr"
    assert "answers" not in ayse  # no health data for admins (D39)
    assert next(user for user in page["items"] if user["id"] == "u2")["onboarded"] is False


def test_search_and_paging(client):
    page = client.get("/v1/admin/users", headers=ADMIN, params={"q": "mehmet"}).json()
    assert [user["id"] for user in page["items"]] == ["u2"]
    page = client.get("/v1/admin/users", headers=ADMIN, params={"limit": 1, "offset": 1}).json()
    assert page["total"] == 3
    assert len(page["items"]) == 1


def test_disable_enable_and_reset(client, directory):
    response = client.post("/v1/admin/users/u1", headers=ADMIN, json={"action": "disable"})
    assert response.status_code == 200
    assert response.json()["enabled"] is False
    assert directory.accounts["u1"].enabled is False

    # a disabled account can't get a reset email until it is enabled again
    assert client.post("/v1/admin/users/u1", headers=ADMIN, json={"action": "password_reset"}).status_code == 409
    client.post("/v1/admin/users/u1", headers=ADMIN, json={"action": "enable"})
    assert client.post("/v1/admin/users/u1", headers=ADMIN, json={"action": "password_reset"}).status_code == 200
    assert directory.reset_emails == ["u1"]


def test_admin_cannot_disable_themselves(client):
    response = client.post("/v1/admin/users/admin-1", headers=ADMIN, json={"action": "disable"})
    assert response.status_code == 409


def test_unknown_user_and_action(client):
    assert client.post("/v1/admin/users/nobody", headers=ADMIN, json={"action": "enable"}).status_code == 404
    assert client.post("/v1/admin/users/u1", headers=ADMIN, json={"action": "delete"}).status_code == 422


def test_without_keycloak_settings_user_management_is_off(tmp_path):
    db = Database(f"sqlite+aiosqlite:///{tmp_path}/p.db")
    app = build_app(ProfileSettings(), db=db, publisher=MemoryPublisher(), verifier=keys.verifier())
    with TestClient(app) as c:
        c.portal.call(db.create_all)
        assert c.get("/v1/admin/users", headers=ADMIN).status_code == 503


def test_deleting_your_account_removes_everything(client, directory):
    publisher = client.app.state.publisher
    client.put("/v1/profile/me", headers=keys.headers("u1"), json={"language": "tr"})
    assert client.delete("/v1/profile/me/account", headers=keys.headers("u1")).status_code == 204
    assert "u1" not in directory.accounts
    assert "u2" in directory.accounts
    assert (publisher.events[-1].type, publisher.events[-1].subject) == ("account.deleted", "u1")
    assert client.get("/v1/profile/me", headers=keys.headers("u1")).json()["language"] == "en"  # a new, empty profile
    assert client.delete("/v1/profile/me/account").status_code == 401


def test_admins_cannot_delete_their_own_account(client, directory):
    assert client.delete("/v1/profile/me/account", headers=ADMIN).status_code == 409
    # also when the role was given after this token was made
    assert client.delete("/v1/profile/me/account", headers=keys.headers("admin-1")).status_code == 409
    assert "admin-1" in directory.accounts
    assert client.app.state.publisher.events == []


def test_nothing_is_deleted_while_the_account_server_is_down(client, directory, monkeypatch):
    async def down(user_id):
        raise DirectoryError("down")

    client.put("/v1/profile/me", headers=keys.headers("u1"), json={"language": "tr"})
    before = len(client.app.state.publisher.events)
    monkeypatch.setattr(directory, "get", down)
    assert client.delete("/v1/profile/me/account", headers=keys.headers("u1")).status_code == 502
    assert len(client.app.state.publisher.events) == before
    assert client.get("/v1/profile/me", headers=keys.headers("u1")).json()["language"] == "tr"
