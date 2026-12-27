"""Run the real workflow on Temporal's time-skipping test server with stand-in activities."""

import uuid
from datetime import timedelta

import pytest
import pytest_asyncio
from temporalio import activity
from temporalio.client import Client
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.exceptions import ApplicationError
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from bodyscript_contracts import (
    Adaptation,
    AdaptationInput,
    ExercisesInput,
    ExtractInput,
    ExtractResult,
    NutritionInput,
    PlanInput,
    PlanResult,
    PrepareInput,
    PrepareResult,
    ScanInput,
    ScanStatus,
    ScanUpdate,
    TaskQueue,
)
from bodyscript_contracts.queues import Activity
from scan_service.workflow import ScanWorkflow

VALUES = {"weight_kg": 89.7, "bmr_kcal": 1624, "ffm_kg": 58.1}


class Steps:
    """Stand-ins for the worker services. Each test sets what they return."""

    def __init__(self, source="pdf", flags=(), read_error=None, plan_error=None, helpers_down=False, ai_busy=0):
        self.source, self.flags, self.read_error, self.plan_error = source, list(flags), read_error, plan_error
        self.helpers_down = helpers_down
        self.ai_busy = ai_busy  # how many tries the AI service refuses
        self.updates: list[ScanUpdate] = []
        self.nutrition_values = None
        self.nutrition_adjustment = None
        self.plan_allowed = "not called"
        self.read_on: str | None = None  # the queue the sheet was read on

    def activities(self):
        @activity.defn(name=Activity.RECORD_SCAN_UPDATE)
        async def record(update: ScanUpdate) -> None:
            self.updates.append(update)

        @activity.defn(name=Activity.PREPARE_SHEET)
        async def prepare(job: PrepareInput) -> PrepareResult:
            if self.read_error:
                raise ApplicationError(self.read_error, type="InBodyReadError", non_retryable=True)
            if self.source == "photo":
                return PrepareResult(source=self.source, image_keys=["i"])
            return PrepareResult(source=self.source, text_key="t")

        @activity.defn(name=Activity.EXTRACT_VALUES)
        async def extract(job: ExtractInput) -> ExtractResult:
            self.read_on = activity.info().task_queue
            return ExtractResult(values=VALUES, flags=self.flags)

        @activity.defn(name=Activity.GET_ADAPTATION)
        async def adapt(job: AdaptationInput) -> Adaptation:
            if self.helpers_down:
                raise ApplicationError("database down", non_retryable=True)
            return Adaptation(adjustment_percent=-5, reason="fat_not_dropping")

        @activity.defn(name=Activity.LIST_ALLOWED_EXERCISES)
        async def allowed(job: ExercisesInput) -> list[str]:
            if self.helpers_down:
                raise ApplicationError("database down", non_retryable=True)
            return ["Leg Press", "Plank"]

        @activity.defn(name=Activity.CALCULATE_NUTRITION)
        async def nutrition(job: NutritionInput) -> dict:
            self.nutrition_values = job.values
            self.nutrition_adjustment = job.adjustment_percent
            return {"calories_kcal": 2014}

        @activity.defn(name=Activity.GENERATE_PLAN)
        async def plan(job: PlanInput) -> PlanResult:
            self.plan_allowed = job.allowed_exercises
            if self.ai_busy:
                self.ai_busy -= 1
                raise ApplicationError("All AI models are busy.", type="AIBusy")
            return PlanResult(error=self.plan_error) if self.plan_error else PlanResult(plan={"days": []})

        return {
            TaskQueue.SCAN: [record],
            TaskQueue.PREPROCESSING: [prepare],
            TaskQueue.EXTRACTION: [extract],
            TaskQueue.EXTRACTION_TEXT: [extract],
            TaskQueue.NUTRITION: [nutrition],
            TaskQueue.PLANNER: [plan],
            TaskQueue.PROGRESS: [adapt],
            TaskQueue.CATALOG: [allowed],
        }

    @property
    def statuses(self):
        return [u.status for u in self.updates]


pytestmark = pytest.mark.asyncio(loop_scope="module")


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def env():
    async with await WorkflowEnvironment.start_time_skipping(data_converter=pydantic_data_converter) as env:
        yield env


async def run(client: Client, steps: Steps, *, confirm=None, wait_for_confirm=False, ai_plan=True, values=None):
    queues = steps.activities()
    workers = [
        Worker(client, task_queue=queue, activities=acts, workflows=[ScanWorkflow] if queue == TaskQueue.SCAN else [])
        for queue, acts in queues.items()
    ]
    answers = {"activity": "moderate", "goal": "lose_fat", "equipment": "gym", "experience": "beginner"}
    scan = ScanInput(
        scan_id=uuid.uuid4(), user_id="u1", object_key="k", answers=answers, ai_plan=ai_plan, values=values
    )
    from contextlib import AsyncExitStack

    async with AsyncExitStack() as stack:
        for worker in workers:
            await stack.enter_async_context(worker)
        handle = await client.start_workflow(
            ScanWorkflow.run, scan, id=f"scan-{scan.scan_id}", task_queue=TaskQueue.SCAN
        )
        if wait_for_confirm:
            for _ in range(50):
                if await handle.query(ScanWorkflow.current_status) == ScanStatus.NEEDS_CONFIRMATION:
                    break
            if confirm is not None:
                await handle.signal(ScanWorkflow.confirm_values, confirm)
        return await handle.result()


async def test_clean_pdf_goes_straight_to_a_plan(env):
    steps = Steps(source="pdf")
    assert await run(env.client, steps) == ScanStatus.COMPLETED
    assert steps.statuses == ["preprocessing", "extracting", "calculating", "planning", "completed"]
    assert steps.updates[-1].plan == {"days": []}
    assert steps.read_on == TaskQueue.EXTRACTION_TEXT  # not in line behind photos


async def test_a_busy_ai_delays_the_plan_instead_of_losing_it(env):
    steps = Steps(ai_busy=5)
    assert await run(env.client, steps) == ScanStatus.COMPLETED
    assert steps.updates[-1].plan == {"days": []}


async def test_an_ai_that_stays_busy_still_leaves_the_targets(env):
    steps = Steps(ai_busy=100)
    assert await run(env.client, steps) == ScanStatus.COMPLETED
    assert steps.updates[-1].plan is None
    assert "try again later" in steps.updates[-1].plan_error
    assert steps.ai_busy == 100 - 8


async def test_values_entered_by_hand_skip_the_reading(env):
    steps = Steps(read_error="there is no sheet")
    typed = {**VALUES, "weight_kg": 70.0}
    assert await run(env.client, steps, values=typed) == ScanStatus.COMPLETED
    assert steps.statuses == ["calculating", "planning", "completed"]
    assert steps.nutrition_values == typed
    assert steps.read_on is None


async def test_photo_waits_for_the_user_and_uses_corrected_values(env):
    steps = Steps(source="photo")
    corrected = {**VALUES, "weight_kg": 90.0}
    assert await run(env.client, steps, confirm=corrected, wait_for_confirm=True) == ScanStatus.COMPLETED
    assert "needs_confirmation" in steps.statuses
    assert steps.nutrition_values == corrected
    assert steps.read_on == TaskQueue.EXTRACTION


async def test_flags_wait_for_confirmation_even_on_pdf(env):
    steps = Steps(source="pdf", flags=["bmr_kcal"])
    await run(env.client, steps, confirm=VALUES, wait_for_confirm=True)
    waiting = next(u for u in steps.updates if u.status == ScanStatus.NEEDS_CONFIRMATION)
    assert waiting.flags == ["bmr_kcal"]


async def test_unconfirmed_scan_expires_after_seven_days(env):
    steps = Steps(source="photo")
    assert await run(env.client, steps, wait_for_confirm=True) == ScanStatus.EXPIRED  # time skips ahead
    assert steps.statuses[-1] == "expired"


async def test_unreadable_sheet_fails_with_the_users_message(env):
    steps = Steps(read_error="We could not read this sheet. Please upload a clear photo.")
    assert await run(env.client, steps) == ScanStatus.FAILED
    assert steps.updates[-1].error == "We could not read this sheet. Please upload a clear photo."


async def test_plan_failure_still_completes_with_nutrition(env):
    steps = Steps(plan_error="Could not create a safe plan after 3 tries. Please try again.")
    assert await run(env.client, steps) == ScanStatus.COMPLETED
    assert steps.updates[-1].plan is None
    assert "safe plan" in steps.updates[-1].plan_error


async def test_without_permission_the_ai_is_never_called(env):
    steps = Steps(source="pdf")
    assert await run(env.client, steps, ai_plan=False) == ScanStatus.COMPLETED
    assert steps.statuses == ["preprocessing", "extracting", "calculating", "completed"]
    assert steps.updates[-1].nutrition is not None
    assert steps.updates[-1].plan is None and steps.updates[-1].plan_error is None


async def test_progress_and_catalog_shape_the_plan(env):
    steps = Steps(source="pdf")
    assert await run(env.client, steps) == ScanStatus.COMPLETED
    assert steps.nutrition_adjustment == -5
    assert steps.plan_allowed == ["Leg Press", "Plank"]


async def test_scan_still_finishes_when_progress_and_catalog_are_down(env):
    steps = Steps(source="pdf", helpers_down=True)
    assert await run(env.client, steps) == ScanStatus.COMPLETED
    assert steps.nutrition_adjustment == 0
    assert steps.plan_allowed is None  # the planner falls back to the bundled list


async def test_confirm_timeout_is_a_week():
    from scan_service.workflow import CONFIRM_TIMEOUT

    assert timedelta(days=7) == CONFIRM_TIMEOUT
