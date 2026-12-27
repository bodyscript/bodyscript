import logging

from temporalio import activity
from temporalio.exceptions import ApplicationError

from bodyscript_contracts import PlanInput, PlanResult
from bodyscript_contracts.queues import Activity
from bodyscript_core.llm import LLMClient, LLMUnavailableError, default_client
from bodyscript_core.planning import PlanGenerationError, generate_plan

log = logging.getLogger(__name__)

NOT_NOW = "We couldn't create your plan right now. Please try again later."


class PlannerActivities:
    def __init__(self, llm: LLMClient | None = None):
        self._llm = llm

    @property
    def llm(self) -> LLMClient:
        if self._llm is None:
            self._llm = default_client()
        return self._llm

    @activity.defn(name=Activity.GENERATE_PLAN)
    def generate(self, job: PlanInput) -> PlanResult:
        """Ask the AI for a plan; only plans that pass every safety check come back."""
        try:
            plan = generate_plan(job.nutrition, job.answers, job.values, llm=self.llm, allowed=job.allowed_exercises)
        except LLMUnavailableError as error:  # busy, not broken: the workflow waits and asks again
            log.warning("scan %s: AI busy: %s", job.scan_id, error)
            raise ApplicationError(str(error), type="AIBusy") from error
        except PlanGenerationError as error:
            log.warning("scan %s: no plan: %s", job.scan_id, error)
            return PlanResult(error=str(error))
        except RuntimeError as error:  # e.g. GEMINI_API_KEY missing: a setup problem, not the user's
            log.error("scan %s: planner is not configured: %s", job.scan_id, error)
            return PlanResult(error=NOT_NOW)
        log.info("scan %s: plan ready after %s attempt(s) with %s", job.scan_id, plan["attempts"], plan["model"])
        return PlanResult(plan=plan)
