"""Scan worker: runs the scan workflow and its bookkeeping activities, and deletes the scans of deleted accounts.

Run: scan-worker
"""

import asyncio

from bodyscript_contracts import EventType, TaskQueue
from bodyscript_kit.db import Database
from bodyscript_kit.events import consume, publisher_for
from bodyscript_kit.logging import setup_logging
from bodyscript_kit.storage import store_from_settings
from bodyscript_kit.temporal import connect_temporal, run_worker

from .activities import ScanActivities
from .config import ScanSettings
from .deletion import AccountDeletedHandler
from .workflow import ScanWorkflow


async def serve() -> None:
    settings = ScanSettings(service_name="scan-worker")
    setup_logging(settings.log_level, settings.service_name)
    db = Database(settings.database_url)
    publisher = publisher_for(settings.rabbitmq_url)
    activities = ScanActivities(db.sessions, publisher)
    if not settings.rabbitmq_url:
        raise RuntimeError("BODYSCRIPT_RABBITMQ_URL is required for the scan worker")
    handler = AccountDeletedHandler(
        db.sessions, store_from_settings(settings), publisher, lambda: connect_temporal(settings, attempts=3)
    )
    await consume(settings.rabbitmq_url, "scan", [EventType.ACCOUNT_DELETED], handler)
    await run_worker(settings, TaskQueue.SCAN, workflows=[ScanWorkflow], activities=[activities.record_scan_update])


def main() -> None:
    asyncio.run(serve())


if __name__ == "__main__":
    main()
