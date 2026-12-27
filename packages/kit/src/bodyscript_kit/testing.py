"""Helpers for service tests: sign real tokens with a throwaway key, no Keycloak needed."""

import time
from types import SimpleNamespace
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from .auth import TokenVerifier

TEST_ISSUER = "http://test-issuer/realms/bodyscript"


class TestKeys:
    __test__ = False  # not a pytest test class

    def __init__(self) -> None:
        self.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.public_key = self.private_key.public_key()

    def get_signing_key_from_jwt(self, token: str) -> Any:
        return SimpleNamespace(key=self.public_key)

    def verifier(self) -> TokenVerifier:
        return TokenVerifier(TEST_ISSUER, "unused", key_source=self)

    def token(
        self, sub: str = "user-1", roles: tuple[str, ...] = ("user",), expires_in: int = 300, **claims: Any
    ) -> str:
        now = int(time.time())
        payload = {
            "sub": sub,
            "iss": TEST_ISSUER,
            "iat": now,
            "exp": now + expires_in,
            "realm_access": {"roles": list(roles)},
            "email": f"{sub}@example.com",
            "name": sub.title(),
            **claims,
        }
        return jwt.encode(payload, self.private_key, algorithm="RS256")

    def headers(self, sub: str = "user-1", roles: tuple[str, ...] = ("user",)) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token(sub, roles)}"}
