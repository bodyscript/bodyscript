"""Progress worker: records scans from events and answers adaptation requests. Run: progress-worker"""

import asyncio

from bodyscript_contracts import EventType, TaskQueue
from bodyscript_kit import ServiceSettings
from bodyscript_kit.db import Database
from bodyscript_kit.events import consume
from bodyscript_kit.logging import setup_logging
from bodyscript_kit.temporal import run_worker

from .activities import ProgressActivities
from .store import EventHandler


async def serve() -> None:
    settings = ServiceSettings(service_name="progress-worker")
    setup_logging(settings.log_level, settings.service_name)
    db = Database(settings.database_url)
    if not settings.rabbitmq_url:
        raise RuntimeError("BODYSCRIPT_RABBITMQ_URL is required for the progress worker")
    await consume(
        settings.rabbitmq_url,
        "progress",
        [EventType.SCAN_COMPLETED, EventType.SCAN_DELETED, EventType.ACCOUNT_DELETED],
        EventHandler(db.sessions),
    )
    activities = ProgressActivities(db.sessions)
    await run_worker(settings, TaskQueue.PROGRESS, activities=[activities.get_adaptation], max_concurrent_activities=8)


def main() -> None:
    asyncio.run(serve())


if __name__ == "__main__":
    main()
