import json
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from bodyscript_contracts import Event, EventType
from bodyscript_kit.db import Database
from bodyscript_kit.testing import TestKeys
from notification_service.config import NotificationSettings
from notification_service.handler import EventHandler
from notification_service.main import build_app
from notification_service.push import FcmSender, LogSender

keys = TestKeys()


def event(kind, user="u1", **data):
    return Event(type=kind, source="test", subject=user, data={"scan_id": str(uuid.uuid4()), **data})


@pytest.fixture
def db(tmp_path):
    return Database(f"sqlite+aiosqlite:///{tmp_path}/n.db")


@pytest.fixture
def sender():
    return LogSender()


@pytest.fixture
def client(db):
    app = build_app(NotificationSettings(), db=db, verifier=keys.verifier())
    with TestClient(app) as c:
        c.portal.call(db.create_all)
        yield c


def test_events_fill_the_inbox_in_the_users_language(client, db, sender):
    handle = EventHandler(db.sessions, sender)
    assert (
        client.put(
            "/v1/notifications/devices",
            json={"token": "device-token-123", "platform": "android"},
            headers=keys.headers("u1"),
        ).status_code
        == 204
    )
    client.portal.call(
        handle, Event(type=EventType.PROFILE_UPDATED, source="profile", subject="u1", data={"language": "tr"})
    )
    done = event(EventType.SCAN_COMPLETED, has_plan=True)
    client.portal.call(handle, done)
    client.portal.call(handle, done)  # duplicate delivery is ignored
    client.portal.call(handle, event(EventType.SCAN_NEEDS_CONFIRMATION))

    inbox = client.get("/v1/notifications", headers=keys.headers("u1")).json()
    assert inbox["unread"] == 2
    assert [n["title"] for n in inbox["items"]] == ["Tarama değerlerini kontrol et", "Planın hazır"]
    assert sender.sent[0] == (["device-token-123"], "Planın hazır")

    first = inbox["items"][0]["id"]
    assert client.post(f"/v1/notifications/{first}/read", headers=keys.headers("someone-else")).status_code == 404
    assert client.post(f"/v1/notifications/{first}/read", headers=keys.headers("u1")).status_code == 204
    assert client.get("/v1/notifications", headers=keys.headers("u1")).json()["unread"] == 1
    assert client.post("/v1/notifications/read-all", headers=keys.headers("u1")).status_code == 204
    assert client.get("/v1/notifications", headers=keys.headers("u1")).json()["unread"] == 0


def test_messages_for_each_outcome(client, db, sender):
    handle = EventHandler(db.sessions, sender)
    client.portal.call(handle, event(EventType.SCAN_COMPLETED, user="u2", has_plan=False))
    client.portal.call(handle, event(EventType.SCAN_FAILED, user="u2"))
    client.portal.call(handle, event(EventType.SCAN_DELETED, user="u2"))  # not something we notify about
    titles = [n["title"] for n in client.get("/v1/notifications", headers=keys.headers("u2")).json()["items"]]
    assert titles == ["We couldn't read your sheet", "Your results are ready"]
    assert sender.sent == []  # no devices registered


def test_account_deletion_clears_inbox_devices_and_language(client, db, sender):
    handle = EventHandler(db.sessions, sender)
    for user in ("gone", "stays"):
        client.put(
            "/v1/notifications/devices",
            json={"token": f"token-of-{user}", "platform": "ios"},
            headers=keys.headers(user),
        )
        client.portal.call(
            handle, Event(type=EventType.PROFILE_UPDATED, source="profile", subject=user, data={"language": "tr"})
        )
        client.portal.call(handle, event(EventType.SCAN_COMPLETED, user=user, has_plan=True))
    client.portal.call(handle, Event(type=EventType.ACCOUNT_DELETED, source="profile", subject="gone"))
    assert client.get("/v1/notifications", headers=keys.headers("gone")).json()["items"] == []
    assert len(client.get("/v1/notifications", headers=keys.headers("stays")).json()["items"]) == 1
    admin = keys.headers("a", ("admin",))
    assert client.get("/v1/admin/notifications/stats", headers=admin).json()["devices"] == 1


def test_devices_and_admin_stats(client):
    h = keys.headers("u3")
    assert (
        client.put("/v1/notifications/devices", json={"token": "short", "platform": "ios"}, headers=h).status_code
        == 422
    )
    client.put("/v1/notifications/devices", json={"token": "ios-token-abcdef", "platform": "ios"}, headers=h)
    assert client.get("/v1/admin/notifications/stats", headers=h).status_code == 403
    admin = keys.headers("a", ("admin",))
    assert client.get("/v1/admin/notifications/stats", headers=admin).json()["devices_by_platform"] == {"ios": 1}
    assert client.delete("/v1/notifications/devices/ios-token-abcdef", headers=h).status_code == 204
    assert client.get("/v1/admin/notifications/stats", headers=admin).json()["devices"] == 0


async def test_fcm_sender_reports_dead_tokens():
    def respond(request: httpx.Request) -> httpx.Response:
        token = request.read().decode()
        assert json.loads(token)["message"]["apns"]["payload"]["aps"]["sound"] == "default"
        if "dead" in token:
            return httpx.Response(
                404, json={"error": {"status": "NOT_FOUND", "details": [{"errorCode": "UNREGISTERED"}]}}
            )
        return httpx.Response(200, json={"name": "projects/p/messages/1"})

    sender = FcmSender.__new__(FcmSender)  # skip loading a real service account
    sender.url = "https://fcm.test/send"
    sender.client = httpx.AsyncClient(transport=httpx.MockTransport(respond))

    async def token() -> str:
        return "access-token"

    sender._token = token  # type: ignore[method-assign]
    reached, invalid = await sender.send(["good-token", "dead-token"], "Hi", "Body", {"kind": "plan_ready"})
    assert (reached, invalid) == (1, ["dead-token"])
