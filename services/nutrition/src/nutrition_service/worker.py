"""nutrition worker. Run: nutrition-worker"""

import asyncio

from bodyscript_contracts import TaskQueue
from bodyscript_kit import ServiceSettings
from bodyscript_kit.logging import setup_logging
from bodyscript_kit.temporal import run_worker

from .activities import calculate


async def serve() -> None:
    settings = ServiceSettings(service_name="nutrition")
    setup_logging(settings.log_level, settings.service_name)
    await run_worker(settings, TaskQueue.NUTRITION, activities=[calculate], max_concurrent_activities=8)


def main() -> None:
    asyncio.run(serve())


if __name__ == "__main__":
    main()
