"""Rehearse an event: many people sign in, upload their sheet and confirm it at the same moment, each on an own account.

    uv run python scripts/event_load.py [people] [--pdf | --photos]    (default: half and half)

Local stack only: it creates throwaway accounts through the local Keycloak and deletes them afterwards. AI plans are
off, so no Gemini request is made; what this measures is our own server: sign-in, uploads, reading sheets, polling.
"""

import asyncio
import json
import sys
import time
from collections import Counter
from pathlib import Path

import httpx
from e2e_scan import ANSWERS, GATEWAY

KEYCLOAK = "http://localhost:8080"
FIXTURES = Path(__file__).resolve().parents[1] / "packages/core/evaluation/fixtures"
PASSWORD = "event-password-local"
ADMIN = {"username": "admin", "password": "keycloak-admin-local"}  # local development only, docker-compose.yml


class Person:
    def __init__(self, number: int, client: httpx.AsyncClient, sheet: Path):
        self.email = f"event-{number}@bodyscript.local"
        self.client, self.sheet = client, sheet
        self.headers: dict[str, str] = {}
        self.took: dict[str, float] = {}
        self.result = "?"

    async def call(self, answers: list, method: str, path: str, **kwargs) -> httpx.Response:
        started = time.perf_counter()
        response = await self.client.request(method, GATEWAY + path, headers=self.headers, **kwargs)
        answers.append((response.status_code, time.perf_counter() - started))
        return response

    async def sign_in(self) -> None:
        started = time.perf_counter()
        form = {"grant_type": "password", "client_id": "bodyscript-mobile", "scope": "openid"}
        response = await self.client.post(
            f"{KEYCLOAK}/realms/bodyscript/protocol/openid-connect/token",
            data=form | {"username": self.email, "password": PASSWORD},
        )
        response.raise_for_status()
        self.headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
        self.took["sign in"] = time.perf_counter() - started

    async def scan(self, answers: list) -> None:
        started = time.perf_counter()
        form = {"answers": json.dumps(ANSWERS), "ai_plan": "false"}
        upload = await self.call(
            answers, "POST", "/v1/scans", data=form, files={"file": (self.sheet.name, self.sheet.read_bytes())}
        )
        self.took["upload"] = time.perf_counter() - started
        if upload.status_code != 202:
            self.result = f"refused {upload.status_code}"
            return
        path, polls = f"/v1/scans/{upload.json()['id']}", 0
        while time.perf_counter() - started < 1200:
            await asyncio.sleep(2 if polls < 20 else 5)  # like the app
            polls += 1
            scan = (await self.call(answers, "GET", path)).json()
            status = scan.get("status")
            if status == "needs_confirmation":
                self.took["read"] = time.perf_counter() - started
                await self.call(answers, "POST", path + "/confirm", json={"values": scan["values"]})
                self.result = "read, waiting for corrections" if scan["flags"] else "read"
                if scan["flags"]:
                    return
            elif status in ("completed", "failed"):
                self.took.setdefault("read", time.perf_counter() - started)
                self.result = status
                return
        self.result = "timed out"


def show(name: str, seconds: list[float]) -> None:
    if seconds:
        ordered = sorted(seconds)
        middle, slow = ordered[len(ordered) // 2], ordered[int(len(ordered) * 0.95) - (len(ordered) >= 20)]
        print(f"  {name:<14} median {middle:6.2f} s   95% under {slow:6.2f} s   slowest {ordered[-1]:6.2f} s")


async def admin_headers(client: httpx.AsyncClient) -> dict[str, str]:
    token = await client.post(
        f"{KEYCLOAK}/realms/master/protocol/openid-connect/token",
        data={"grant_type": "password", "client_id": "admin-cli", **ADMIN},
    )
    return {"Authorization": f"Bearer {token.raise_for_status().json()['access_token']}"}


async def main() -> None:
    people = int(next((a for a in sys.argv[1:] if a.isdigit()), 30))
    pdfs, photos = sorted((FIXTURES / "pdf").glob("*.pdf")), sorted((FIXTURES / "photos").glob("photo_*.jpeg"))
    mixed = [sheet for pair in zip(photos, pdfs, strict=True) for sheet in pair]
    sheets = pdfs if "--pdf" in sys.argv else photos if "--photos" in sys.argv else mixed
    limits = httpx.Limits(max_connections=people * 2)
    async with httpx.AsyncClient(timeout=60, limits=limits) as client:
        admin = await admin_headers(client)
        users = f"{KEYCLOAK}/admin/realms/bodyscript/users"
        crowd = [Person(n, client, sheets[n % len(sheets)]) for n in range(people)]
        try:
            for person in crowd:
                account = {
                    "username": person.email,
                    "email": person.email,
                    "emailVerified": True,
                    "enabled": True,
                    "firstName": "Event",
                    "lastName": "Guest",
                    "credentials": [{"type": "password", "value": PASSWORD, "temporary": False}],
                }
                (await client.post(users, headers=admin, json=account)).raise_for_status()
            await asyncio.gather(*(person.sign_in() for person in crowd))
            answers: list[tuple[int, float]] = []
            started = time.perf_counter()
            await asyncio.gather(*(person.scan(answers) for person in crowd))
            print(f"{people} people, {time.perf_counter() - started:.0f} s until the last one was done")
            for step in ("sign in", "upload", "read"):
                show(step, [person.took[step] for person in crowd if step in person.took])
            show("every request", [seconds for _, seconds in answers])
            print("  answers:", dict(Counter(code for code, _ in answers)))
            print("  results:", dict(Counter(person.result for person in crowd)))
        finally:
            for person in crowd:
                if person.headers:
                    await client.delete(f"{GATEWAY}/v1/profile/me/account", headers=person.headers)
            admin = await admin_headers(client)  # the first token lasts only a minute
            left = await client.get(users, headers=admin, params={"search": "event-", "max": 1000})
            for user in left.json():
                await client.delete(f"{users}/{user['id']}", headers=admin)


if __name__ == "__main__":
    asyncio.run(main())
