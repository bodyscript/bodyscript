"""extraction worker. Run: extraction-worker"""

import asyncio

from bodyscript_contracts import TaskQueue
from bodyscript_kit import ServiceSettings
from bodyscript_kit.logging import setup_logging
from bodyscript_kit.storage import store_from_settings
from bodyscript_kit.temporal import run_worker

from .activities import ExtractionActivities


async def serve() -> None:
    settings = ServiceSettings(service_name="extraction")
    setup_logging(settings.log_level, settings.service_name)
    extract = ExtractionActivities(store_from_settings(settings)).extract
    await asyncio.gather(
        run_worker(settings, TaskQueue.EXTRACTION, activities=[extract], max_concurrent_activities=2),
        run_worker(settings, TaskQueue.EXTRACTION_TEXT, activities=[extract], max_concurrent_activities=4),
    )


def main() -> None:
    asyncio.run(serve())


if __name__ == "__main__":
    main()
