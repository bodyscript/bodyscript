from sqlalchemy.ext.asyncio import async_sessionmaker
from temporalio import activity

from bodyscript_contracts import Adaptation, AdaptationInput
from bodyscript_contracts.queues import Activity
from bodyscript_kit.db import utcnow

from . import analysis
from .store import history


class ProgressActivities:
    def __init__(self, sessions: async_sessionmaker):
        self.sessions = sessions

    @activity.defn(name=Activity.GET_ADAPTATION)
    async def get_adaptation(self, job: AdaptationInput) -> Adaptation:
        async with self.sessions() as session:
            points = analysis.snapshots(await history(session, job.user_id))
        return analysis.adaptation(points, job.goal, utcnow())
