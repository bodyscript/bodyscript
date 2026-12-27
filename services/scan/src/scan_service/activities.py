"""Bookkeeping steps of the scan workflow: save progress and announce it as events."""

import logging

from sqlalchemy.ext.asyncio import async_sessionmaker
from temporalio import activity

from bodyscript_contracts import Event, EventType, ScanStatus, ScanUpdate
from bodyscript_contracts.queues import Activity
from bodyscript_kit.db import utcnow
from bodyscript_kit.events import EventPublisher

from .models import Scan

log = logging.getLogger(__name__)

MEASURED = ("weight_kg", "bfm_kg", "smm_kg", "pbf_percent", "ffm_kg", "bmr_kcal")

EVENT_FOR = {
    ScanStatus.NEEDS_CONFIRMATION: EventType.SCAN_NEEDS_CONFIRMATION,
    ScanStatus.COMPLETED: EventType.SCAN_COMPLETED,
    ScanStatus.FAILED: EventType.SCAN_FAILED,
}


class ScanActivities:
    def __init__(self, sessions: async_sessionmaker, publisher: EventPublisher):
        self.sessions = sessions
        self.publisher = publisher

    @activity.defn(name=Activity.RECORD_SCAN_UPDATE)
    async def record_scan_update(self, update: ScanUpdate) -> None:
        async with self.sessions() as session:
            scan = await session.get(Scan, update.scan_id)
            if scan is None:  # the user deleted the scan while it was running
                log.info("scan %s no longer exists; skipping update", update.scan_id)
                return
            scan.status = update.status
            for field in ("source", "values", "flags", "nutrition", "plan", "plan_error", "error"):
                value = getattr(update, field)
                if value is not None:
                    setattr(scan, field, value)
            if update.status.finished:
                scan.completed_at = utcnow()
            await session.commit()
            user_id = scan.user_id
            data: dict = {"scan_id": str(update.scan_id), "status": update.status}
            if update.status == ScanStatus.COMPLETED:
                # carry the measurement, so progress and notifications never have to call back
                values, nutrition = scan.values or {}, scan.nutrition or {}
                data |= {
                    "has_plan": update.plan is not None,
                    "measured_at": scan.created_at.isoformat(),
                    "goal": scan.answers.get("goal"),
                    "values": {k: values.get(k) for k in MEASURED},
                    "calories_kcal": nutrition.get("calories_kcal"),
                    "adjustment_percent": nutrition.get("adjustment_percent", 0),
                }

        event_type = EVENT_FOR.get(update.status)
        if event_type is not None:
            await self.publisher.publish(Event(type=event_type, source="scan", subject=user_id, data=data))
