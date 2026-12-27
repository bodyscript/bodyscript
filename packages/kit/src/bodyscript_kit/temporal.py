"""Connect to Temporal (decision D6) and run workers."""

import asyncio
import logging
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.worker import Worker

from .settings import ServiceSettings

log = logging.getLogger(__name__)


async def connect_temporal(settings: ServiceSettings, attempts: int = 30) -> Client:
    """Connect, waiting for Temporal to come up (it starts slower than our services)."""
    for attempt in range(1, attempts + 1):
        try:
            return await Client.connect(
                settings.temporal_address,
                namespace=settings.temporal_namespace,
                data_converter=pydantic_data_converter,
            )
        except Exception as error:
            if attempt == attempts:
                raise
            log.warning("Temporal not ready (%s), retrying in 2 s", error)
            await asyncio.sleep(2)
    raise RuntimeError("unreachable")


async def run_worker(
    settings: ServiceSettings,
    task_queue: str,
    *,
    activities: Sequence[Callable[..., Any]] = (),
    workflows: Sequence[type] = (),
    max_concurrent_activities: int = 4,
) -> None:
    """Run a worker until the process stops. Plain (sync) activities run in a thread pool."""
    client = await connect_temporal(settings)
    with ThreadPoolExecutor(max_workers=max_concurrent_activities) as pool:
        worker = Worker(
            client,
            task_queue=task_queue,
            activities=list(activities),
            workflows=list(workflows),
            activity_executor=pool,
            max_concurrent_activities=max_concurrent_activities,
        )
        log.info("worker listening on task queue %s", str(task_queue))
        await worker.run()
