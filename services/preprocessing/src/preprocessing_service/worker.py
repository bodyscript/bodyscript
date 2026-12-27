"""preprocessing worker. Run: preprocessing-worker"""

import asyncio

from bodyscript_contracts import TaskQueue
from bodyscript_kit import ServiceSettings
from bodyscript_kit.logging import setup_logging
from bodyscript_kit.storage import store_from_settings
from bodyscript_kit.temporal import run_worker

from .activities import PreprocessingActivities


async def serve() -> None:
    settings = ServiceSettings(service_name="preprocessing")
    setup_logging(settings.log_level, settings.service_name)
    await run_worker(
        settings,
        TaskQueue.PREPROCESSING,
        activities=[PreprocessingActivities(store_from_settings(settings)).prepare],
        max_concurrent_activities=2,
    )


def main() -> None:
    asyncio.run(serve())


if __name__ == "__main__":
    main()
