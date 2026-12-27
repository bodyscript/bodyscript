import logging
import uuid
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bodyscript_contracts import Event, EventType

from .models import Measurement

log = logging.getLogger(__name__)
NEEDED = ("weight_kg", "bfm_kg", "smm_kg", "pbf_percent", "ffm_kg", "bmr_kcal")


async def history(session: AsyncSession, user_id: str) -> list[Measurement]:
    rows = await session.scalars(
        select(Measurement).where(Measurement.user_id == user_id).order_by(Measurement.measured_at)
    )
    return list(rows)


class EventHandler:
    """Keeps measurements in step with the scan service's events."""

    def __init__(self, sessions: async_sessionmaker):
        self.sessions = sessions

    async def __call__(self, event: Event) -> None:
        if event.type == EventType.ACCOUNT_DELETED:
            async with self.sessions() as session:
                await session.execute(delete(Measurement).where(Measurement.user_id == event.subject))
                await session.commit()
            return
        data = event.data
        scan_id = uuid.UUID(data["scan_id"])
        async with self.sessions() as session:
            if event.type == EventType.SCAN_DELETED:
                await session.execute(delete(Measurement).where(Measurement.scan_id == scan_id))
            elif event.type == EventType.SCAN_COMPLETED:
                values = data.get("values") or {}
                if any(values.get(k) is None for k in NEEDED):
                    log.warning("scan %s completed without full values; not tracked", scan_id)
                    return
                await session.merge(
                    Measurement(
                        scan_id=scan_id,
                        user_id=event.subject,
                        measured_at=datetime.fromisoformat(data["measured_at"]),
                        goal=data["goal"],
                        calories_kcal=data.get("calories_kcal"),
                        adjustment_percent=data.get("adjustment_percent", 0),
                        **{k: values[k] for k in NEEDED},
                    )
                )
            else:
                return
            await session.commit()
