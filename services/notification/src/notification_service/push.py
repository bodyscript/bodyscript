"""Send push notifications through Firebase Cloud Messaging, HTTP v1 API (decision D24)."""

import logging
from typing import Protocol

import httpx
from starlette.concurrency import run_in_threadpool

log = logging.getLogger(__name__)
FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"


class PushSender(Protocol):
    async def send(self, tokens: list[str], title: str, body: str, data: dict[str, str]) -> tuple[int, list[str]]:
        """Returns (devices reached, tokens that are no longer valid)."""
        ...


class LogSender:
    """Used until Firebase is set up: the inbox still works, pushes are only logged."""

    def __init__(self) -> None:
        self.sent: list[tuple[list[str], str]] = []

    async def send(self, tokens: list[str], title: str, body: str, data: dict[str, str]) -> tuple[int, list[str]]:
        self.sent.append((tokens, title))
        log.info("push to %d device(s) not sent (FCM not configured): %s", len(tokens), title)
        return 0, []


class FcmSender:
    def __init__(self, credentials_file: str, project_id: str, client: httpx.AsyncClient | None = None):
        from google.oauth2 import service_account

        self.credentials = service_account.Credentials.from_service_account_file(credentials_file, scopes=[FCM_SCOPE])
        self.url = f"https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"
        self.client = client or httpx.AsyncClient(timeout=10)

    async def _token(self) -> str:
        if not self.credentials.valid:
            from google.auth.transport.requests import Request

            await run_in_threadpool(self.credentials.refresh, Request())
        return self.credentials.token

    async def send(self, tokens: list[str], title: str, body: str, data: dict[str, str]) -> tuple[int, list[str]]:
        headers = {"Authorization": f"Bearer {await self._token()}"}
        reached, invalid = 0, []
        for token in tokens:
            message = {
                "message": {
                    "token": token,
                    "notification": {"title": title, "body": body},
                    "data": data,
                    "android": {"priority": "high"},
                    "apns": {"payload": {"aps": {"sound": "default"}}},  # silent on iPhones without it
                }
            }
            response = await self.client.post(self.url, json=message, headers=headers)
            if response.status_code == 200:
                reached += 1
            elif response.status_code == 404 or "UNREGISTERED" in response.text:
                invalid.append(token)  # app uninstalled or token rotated
            else:
                log.warning("FCM refused a push (%s): %s", response.status_code, response.text[:200])
        return reached, invalid


def sender_from_settings(settings) -> PushSender:
    if settings.fcm_credentials_file and settings.fcm_project_id:
        return FcmSender(settings.fcm_credentials_file, settings.fcm_project_id)
    return LogSender()
