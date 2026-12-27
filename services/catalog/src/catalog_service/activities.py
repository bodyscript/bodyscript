from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker
from temporalio import activity

from bodyscript_contracts import ExercisesInput
from bodyscript_contracts.queues import Activity

from .models import Exercise, allowed_levels


class CatalogActivities:
    def __init__(self, sessions: async_sessionmaker):
        self.sessions = sessions

    @activity.defn(name=Activity.LIST_ALLOWED_EXERCISES)
    async def allowed_exercises(self, job: ExercisesInput) -> list[str]:
        """Names the AI may use for this user: enabled, right level, and home-friendly if needed."""
        query = select(Exercise.name).where(
            Exercise.enabled.is_(True), Exercise.level.in_(allowed_levels(job.experience))
        )
        if job.equipment == "home":
            query = query.where(Exercise.home_ok.is_(True))
        async with self.sessions() as session:
            return sorted(await session.scalars(query.order_by(Exercise.name)))
