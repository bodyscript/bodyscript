import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from bodyscript_kit import ServiceSettings, create_app
from bodyscript_kit.auth import CurrentUser, InvalidToken, require_role
from bodyscript_kit.testing import TestKeys

keys = TestKeys()
router = APIRouter()


@router.get("/me")
async def me(user: CurrentUser) -> dict:
    return {"id": user.id, "roles": sorted(user.roles)}


@router.get("/admin", dependencies=[require_role("admin")])
async def admin_only() -> dict:
    return {"ok": True}


@pytest.fixture
def client():
    app = create_app(ServiceSettings(), title="test", routers=[router], verifier=keys.verifier())
    with TestClient(app) as c:
        yield c


def test_valid_token_gives_the_user(client):
    response = client.get("/me", headers=keys.headers("abc", ("user", "admin")))
    assert response.status_code == 200
    assert response.json() == {"id": "abc", "roles": ["admin", "user"]}


def test_missing_and_bad_tokens_are_rejected(client):
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_expired_and_foreign_tokens_are_rejected():
    verifier = keys.verifier()
    with pytest.raises(InvalidToken):
        verifier.verify(keys.token(expires_in=-10))
    with pytest.raises(InvalidToken):
        verifier.verify(TestKeys().token())  # signed by another key
    with pytest.raises(InvalidToken):
        verifier.verify(keys.token(iss="http://evil"))


def test_roles_are_enforced(client):
    assert client.get("/admin", headers=keys.headers("u", ("user",))).status_code == 403
    assert client.get("/admin", headers=keys.headers("a", ("admin",))).status_code == 200


def test_health_and_request_id(client):
    response = client.get("/health/live", headers={"x-request-id": "abc123"})
    assert response.json() == {"status": "ok"}
    assert response.headers["x-request-id"] == "abc123"
    assert client.get("/health/ready").status_code == 200
