import uuid

import pytest

from bodyscript_contracts import Event, EventType
from bodyscript_kit.storage import ObjectNotFound
from scan_service.deletion import AccountDeletedHandler

from .test_api import upload


def deleted(user_id):
    return Event(type=EventType.ACCOUNT_DELETED, source="profile", subject=user_id)


@pytest.fixture
def handler(db, store, publisher, temporal):
    async def get_temporal():
        return temporal

    return AccountDeletedHandler(db.sessions, store, publisher, get_temporal, retry_delays=(0,))


def test_account_deletion_removes_every_scan_of_that_user(client, keys, temporal, store, publisher, handler, set_scan):
    done, running = upload(client, keys).json()["id"], upload(client, keys).json()["id"]
    upload(client, keys, user="someone-else")
    set_scan(uuid.UUID(done), status="completed")
    files = [arg.object_key for _, arg, _ in temporal.started]

    client.portal.call(handler, deleted("user-1"))

    assert client.get("/v1/scans", headers=keys.headers()).json() == []
    assert temporal.terminated == [f"scan-{running}"]
    assert {e.data["scan_id"] for e in publisher.events if e.type == "scan.deleted"} == {done, running}
    for key in files[:2]:
        with pytest.raises(ObjectNotFound):
            store.get(key)
    assert store.get(files[2])
    assert len(client.get("/v1/scans", headers=keys.headers("someone-else")).json()) == 1
    client.portal.call(handler, deleted("user-1"))  # delivered twice: nothing left to do


def test_account_deletion_survives_a_short_outage(client, keys, store, handler, monkeypatch):
    upload(client, keys)
    real, calls = store.delete_prefix, []

    def flaky(prefix):
        calls.append(prefix)
        if len(calls) == 1:
            raise OSError("storage is restarting")
        real(prefix)

    monkeypatch.setattr(store, "delete_prefix", flaky)
    client.portal.call(handler, deleted("user-1"))
    assert client.get("/v1/scans", headers=keys.headers()).json() == []
