"""Notification worker: turns scan and profile events into inbox entries and pushes. Run: notification-worker"""

import asyncio
import logging

from bodyscript_contracts import EventType
from bodyscript_kit.db import Database
from bodyscript_kit.events import consume
from bodyscript_kit.logging import setup_logging

from .config import NotificationSettings
from .handler import EventHandler
from .push import sender_from_settings

log = logging.getLogger(__name__)
EVENTS = [
    EventType.SCAN_NEEDS_CONFIRMATION,
    EventType.SCAN_COMPLETED,
    EventType.SCAN_FAILED,
    EventType.PROFILE_UPDATED,
    EventType.ACCOUNT_DELETED,
]


async def serve() -> None:
    settings = NotificationSettings(service_name="notification-worker")
    setup_logging(settings.log_level, settings.service_name)
    if not settings.rabbitmq_url:
        raise RuntimeError("BODYSCRIPT_RABBITMQ_URL is required for the notification worker")
    handler = EventHandler(Database(settings.database_url).sessions, sender_from_settings(settings))
    await consume(settings.rabbitmq_url, "notification", [str(e) for e in EVENTS], handler)
    log.info("listening for %s", ", ".join(EVENTS))
    await asyncio.Event().wait()  # run until stopped


def main() -> None:
    asyncio.run(serve())


if __name__ == "__main__":
    main()
