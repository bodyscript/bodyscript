"""Catalog worker: answers the scan workflow's exercise-list requests. Run: catalog-worker"""

import asyncio

from bodyscript_contracts import TaskQueue
from bodyscript_kit import ServiceSettings
from bodyscript_kit.db import Database
from bodyscript_kit.logging import setup_logging
from bodyscript_kit.temporal import run_worker

from .activities import CatalogActivities


async def serve() -> None:
    settings = ServiceSettings(service_name="catalog-worker")
    setup_logging(settings.log_level, settings.service_name)
    activities = CatalogActivities(Database(settings.database_url).sessions)
    await run_worker(
        settings, TaskQueue.CATALOG, activities=[activities.allowed_exercises], max_concurrent_activities=8
    )


def main() -> None:
    asyncio.run(serve())


if __name__ == "__main__":
    main()
