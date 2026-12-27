import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from bodyscript_kit import ServiceSettings, create_app
from bodyscript_kit.auth import CurrentUser
from bodyscript_kit.limits import MemoryCounter, ValkeyCounter
from bodyscript_kit.testing import TestKeys

router = APIRouter()


@router.get("/me")
async def me(user: CurrentUser) -> str:
    return user.id


class Broken:
    async def hit(self, key, seconds):
        raise ConnectionError("no counter")


@pytest.fixture
def keys():
    return TestKeys()


def client(keys, counter):
    app = create_app(ServiceSettings(requests_per_minute=2), title="t", routers=[router], verifier=keys.verifier())
    app.state.counter = counter
    return TestClient(app)


def test_one_account_reaches_its_limit_and_others_do_not(keys):
    c = client(keys, MemoryCounter())
    assert [c.get("/me", headers=keys.headers("a")).status_code for _ in range(3)] == [200, 200, 429]
    refused = c.get("/me", headers=keys.headers("a"))
    assert 1 <= int(refused.headers["retry-after"]) <= 60
    assert "wait a moment" in refused.json()["detail"]
    assert c.get("/me", headers=keys.headers("b")).status_code == 200


def test_a_broken_or_missing_counter_lets_people_through(keys):
    for counter in (Broken(), None):
        c = client(keys, counter)
        assert [c.get("/me", headers=keys.headers()).status_code for _ in range(4)] == [200] * 4


def test_unreachable_valkey_lets_people_through(keys):
    c = client(keys, ValkeyCounter("redis://127.0.0.1:1/0"))
    assert c.get("/me", headers=keys.headers()).status_code == 200


async def test_window_ends(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr("bodyscript_kit.limits.time.monotonic", lambda: clock[0])
    counter = MemoryCounter()
    assert await counter.hit("k", 60) == (1, 60)
    assert await counter.hit("k", 60) == (2, 60)
    clock[0] += 61
    assert await counter.hit("k", 60) == (1, 60)
