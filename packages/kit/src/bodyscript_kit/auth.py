"""Check Keycloak access tokens (decision D14). Every service verifies tokens itself."""

from dataclasses import dataclass, field
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.concurrency import run_in_threadpool

from .limits import limit


@dataclass(frozen=True)
class User:
    id: str
    email: str | None = None
    name: str | None = None
    roles: frozenset[str] = field(default_factory=frozenset)

    def has_role(self, role: str) -> bool:
        return role in self.roles


class InvalidToken(Exception):
    pass


class TokenVerifier:
    def __init__(self, issuer: str, jwks_url: str, audience: str | None = None, key_source: Any = None):
        self.issuer = issuer
        self.audience = audience
        # key_source has get_signing_key_from_jwt(token) -> object with .key (PyJWKClient, or a fake in tests)
        self.keys = key_source or jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)

    def verify(self, token: str) -> User:
        try:
            key = self.keys.get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=self.issuer,
                audience=self.audience,
                options={"verify_aud": self.audience is not None, "require": ["exp", "iss", "sub"]},
            )
        except (jwt.PyJWTError, jwt.PyJWKClientError) as error:
            raise InvalidToken(str(error)) from error
        roles = frozenset(claims.get("realm_access", {}).get("roles", []))
        return User(id=claims["sub"], email=claims.get("email"), name=claims.get("name"), roles=roles)


bearer = HTTPBearer(auto_error=False)


async def current_user(
    request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in.", {"WWW-Authenticate": "Bearer"})
    verifier: TokenVerifier = request.app.state.verifier
    try:
        # fetching signing keys may hit the network the first time, so keep it off the event loop
        user = await run_in_threadpool(verifier.verify, credentials.credentials)
    except InvalidToken:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Your session has expired. Please sign in again.",
            {"WWW-Authenticate": "Bearer"},
        ) from None
    settings = request.app.state.settings
    await limit(request, settings.service_name, user.id, settings.requests_per_minute, 60)
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_role(role: str):
    async def check(user: CurrentUser) -> User:
        if not user.has_role(role):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't have access to this.")
        return user

    return Depends(check)
