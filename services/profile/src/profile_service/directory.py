"""User accounts live in Keycloak (D14). Admins manage them from the portal (D41) through these calls.

The profile service signs in to Keycloak's Admin API as its own service account, which has only the
realm-management roles needed to list users, enable or disable them and send a password-reset email.
"""

import asyncio
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

import httpx


@dataclass
class Account:
    id: str
    email: str | None
    name: str | None
    enabled: bool
    created_at: datetime | None
    is_admin: bool = False


@dataclass
class AccountPage:
    total: int
    items: list[Account] = field(default_factory=list)


class DirectoryError(Exception):
    """Keycloak refused or could not be reached."""


class Directory(Protocol):
    async def search(self, query: str | None, offset: int, limit: int) -> AccountPage: ...
    async def get(self, user_id: str) -> Account | None: ...
    async def set_enabled(self, user_id: str, enabled: bool) -> None: ...
    async def send_password_reset(self, user_id: str) -> None: ...
    async def delete(self, user_id: str) -> None: ...


def _account(raw: dict, admin_ids: set[str]) -> Account:
    first, last = raw.get("firstName"), raw.get("lastName")
    name = " ".join(part for part in (first, last) if part) or None
    created = raw.get("createdTimestamp")
    return Account(
        id=raw["id"],
        email=raw.get("email") or raw.get("username"),
        name=name,
        enabled=bool(raw.get("enabled", True)),
        created_at=datetime.fromtimestamp(created / 1000, UTC) if created else None,
        is_admin=raw["id"] in admin_ids,
    )


class KeycloakDirectory:
    def __init__(self, base_url: str, realm: str, client_id: str, client_secret: str, timeout: float = 10):
        self._admin = f"{base_url.rstrip('/')}/admin/realms/{realm}"
        self._token_url = f"{base_url.rstrip('/')}/realms/{realm}/protocol/openid-connect/token"
        self._client_id, self._client_secret = client_id, client_secret
        self._http = httpx.AsyncClient(timeout=timeout)
        self._token: str | None = None
        self._token_expires = 0.0

    async def close(self) -> None:
        await self._http.aclose()

    async def _bearer(self) -> dict[str, str]:
        if self._token is None or time.monotonic() > self._token_expires:
            response = await self._http.post(
                self._token_url,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                },
            )
            if response.status_code != 200:
                raise DirectoryError(f"Keycloak sign-in failed ({response.status_code}).")
            body = response.json()
            self._token = body["access_token"]
            self._token_expires = time.monotonic() + body.get("expires_in", 60) - 30
        return {"Authorization": f"Bearer {self._token}"}

    async def _call(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            response = await self._http.request(method, self._admin + path, headers=await self._bearer(), **kwargs)
        except httpx.HTTPError as error:
            raise DirectoryError("Keycloak could not be reached.") from error
        if response.status_code == 404:
            return response
        if response.status_code >= 400:
            raise DirectoryError(f"Keycloak refused the request ({response.status_code}).")
        return response

    async def _admin_ids(self, user_ids: list[str]) -> set[str]:
        # each user's own role list needs only view-users; listing the role's members would need view-realm
        async def is_admin(user_id: str) -> bool:
            response = await self._call("GET", f"/users/{user_id}/role-mappings/realm")
            return response.status_code == 200 and any(role["name"] == "admin" for role in response.json())

        results = await asyncio.gather(*(is_admin(user_id) for user_id in user_ids))
        return {user_id for user_id, admin in zip(user_ids, results, strict=True) if admin}

    async def search(self, query: str | None, offset: int, limit: int) -> AccountPage:
        params: dict[str, str | int] = {"first": offset, "max": limit}
        count_params: dict[str, str] = {}
        if query:
            params["search"] = count_params["search"] = query
        users = (await self._call("GET", "/users", params=params)).json()
        total = (await self._call("GET", "/users/count", params=count_params)).json()
        admins = await self._admin_ids([user["id"] for user in users])
        return AccountPage(total=int(total), items=[_account(user, admins) for user in users])

    async def get(self, user_id: str) -> Account | None:
        response = await self._call("GET", f"/users/{user_id}")
        if response.status_code == 404:
            return None
        return _account(response.json(), await self._admin_ids([user_id]))

    async def set_enabled(self, user_id: str, enabled: bool) -> None:
        await self._call("PUT", f"/users/{user_id}", json={"enabled": enabled})
        if not enabled:
            # end their sessions too, so the app's refresh token stops working straight away
            await self._call("POST", f"/users/{user_id}/logout")

    async def send_password_reset(self, user_id: str) -> None:
        await self._call("PUT", f"/users/{user_id}/execute-actions-email", json=["UPDATE_PASSWORD"])

    async def delete(self, user_id: str) -> None:
        await self._call("DELETE", f"/users/{user_id}")  # ends their sessions too; 404: already gone


class MemoryDirectory:
    """In-memory stand-in for tests and runs without Keycloak."""

    def __init__(self, accounts: list[Account] | None = None):
        self.accounts = {account.id: account for account in accounts or []}
        self.reset_emails: list[str] = []

    async def search(self, query: str | None, offset: int, limit: int) -> AccountPage:
        found = [
            account
            for account in self.accounts.values()
            if not query or query.lower() in f"{account.email} {account.name}".lower()
        ]
        found.sort(key=lambda account: account.email or "")
        return AccountPage(total=len(found), items=found[offset : offset + limit])

    async def get(self, user_id: str) -> Account | None:
        return self.accounts.get(user_id)

    async def set_enabled(self, user_id: str, enabled: bool) -> None:
        self.accounts[user_id].enabled = enabled

    async def send_password_reset(self, user_id: str) -> None:
        self.reset_emails.append(user_id)

    async def delete(self, user_id: str) -> None:
        self.accounts.pop(user_id, None)
