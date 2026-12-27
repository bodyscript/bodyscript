"""Deleting scans for good: one at a time, or all of them when an account is deleted (privacy by design, D31)."""

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool
from temporalio.client import Client

from bodyscript_contracts import Event, EventType, ScanStatus
from bodyscript_kit.events import EventPublisher
from bodyscript_kit.storage import ObjectStore

from .models import Scan

log = logging.getLogger(__name__)
GetTemporal = Callable[[], Awaitable[Client]]


async def delete_scan(
    session: AsyncSession, scan: Scan, store: ObjectStore, publisher: EventPublisher, get_temporal: GetTemporal
) -> None:
    """Stop the scan if it is running, then delete its files and results, and tell the other services."""
    scan_id, user_id = scan.id, scan.user_id
    if not ScanStatus(scan.status).finished:
        temporal = await get_temporal()
        with contextlib.suppress(Exception):  # it may have finished a moment ago
            await temporal.get_workflow_handle(scan.workflow_id).terminate("deleted by the user")
    prefix = scan.object_key.rsplit("/", 1)[0] + "/"
    await run_in_threadpool(store.delete_prefix, prefix)
    await run_in_threadpool(store.delete_prefix, f"prepared/{scan_id}/")
    await session.delete(scan)
    await session.commit()
    await publisher.publish(
        Event(type=EventType.SCAN_DELETED, source="scan", subject=user_id, data={"scan_id": str(scan_id)})
    )


class AccountDeletedHandler:
    """Deletes every scan of a user whose account was deleted."""

    def __init__(
        self,
        sessions: async_sessionmaker,
        store: ObjectStore,
        publisher: EventPublisher,
        get_temporal: GetTemporal,
        retry_delays: tuple[float, ...] = (5, 30, 120),
    ):
        self.sessions, self.store, self.publisher, self.get_temporal = sessions, store, publisher, get_temporal
        self.retry_delays = retry_delays

    async def __call__(self, event: Event) -> None:
        if event.type != EventType.ACCOUNT_DELETED:
            return
        # the account is gone, so nobody can ask again: outlast a short outage of the storage or the database
        for delay in self.retry_delays:
            try:
                return await self._delete_all(event.subject)
            except Exception:
                log.exception("could not delete the scans of %s; trying again in %s s", event.subject, delay)
                await asyncio.sleep(delay)
        await self._delete_all(event.subject)

    async def _delete_all(self, user_id: str) -> None:
        async with self.sessions() as session:
            scans = list(await session.scalars(select(Scan).where(Scan.user_id == user_id)))
            for scan in scans:
                await delete_scan(session, scan, self.store, self.publisher, self.get_temporal)
        await run_in_threadpool(self.store.delete_prefix, f"uploads/{user_id}/")  # files without a scan, if any
        log.info("deleted %d scan(s) of a deleted account", len(scans))
