"""planner worker. Run: planner-worker"""

import asyncio

from bodyscript_contracts import TaskQueue
from bodyscript_kit import ServiceSettings
from bodyscript_kit.logging import setup_logging
from bodyscript_kit.temporal import run_worker

from .activities import PlannerActivities


async def serve() -> None:
    settings = ServiceSettings(service_name="planner")
    setup_logging(settings.log_level, settings.service_name)
    await run_worker(
        settings, TaskQueue.PLANNER, activities=[PlannerActivities().generate], max_concurrent_activities=8
    )


def main() -> None:
    asyncio.run(serve())


if __name__ == "__main__":
    main()
