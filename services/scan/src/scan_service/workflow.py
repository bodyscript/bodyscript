"""The scan workflow (decision D6). Each step runs in the service that owns it, on its own task queue.

upload -> preprocessing -> extraction -> [user confirms values]   (skipped when the values were entered by hand)
       -> adaptation (progress) -> nutrition -> allowed exercises (catalog) -> plan -> done

Temporal keeps the workflow's state, so a crashed worker or a user who confirms two days later
simply continues where it stopped. Workflow code must be deterministic: no I/O here, only steps.
"""

from datetime import timedelta
from typing import Any

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, ApplicationError

with workflow.unsafe.imports_passed_through():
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

CONFIRM_TIMEOUT = timedelta(days=7)
# Temporal replays history to resume a workflow, so new steps must be guarded for scans that
# started before them (e.g. one waiting for confirmation during a deploy).
ADAPTIVE_PLANS = "catalog-and-progress-v1"
READ_ERROR = "InBodyReadError"
GENERIC_ERROR = "We couldn't process this sheet. Please try again."

QUICK_RETRY = RetryPolicy(maximum_attempts=3, initial_interval=timedelta(seconds=2))
READ_RETRY = RetryPolicy(
    maximum_attempts=3, initial_interval=timedelta(seconds=2), non_retryable_error_types=[READ_ERROR]
)


# The AI service is often busy for a minute or two. The user is told when the plan is ready, so waiting in line beats
# finishing without a plan. PLAN_DEADLINE covers the queue, every try and the pauses between them.
PLAN_RETRY = RetryPolicy(
    maximum_attempts=8,
    initial_interval=timedelta(seconds=20),
    backoff_coefficient=1.5,
    maximum_interval=timedelta(minutes=2),
)
PLAN_DEADLINE = timedelta(minutes=30)


def user_message(error: ActivityError) -> str:
    cause = error.cause
    if isinstance(cause, ApplicationError) and cause.type == READ_ERROR:
        return cause.message
    return GENERIC_ERROR


@workflow.defn(name="ScanWorkflow")
class ScanWorkflow:
    def __init__(self) -> None:
        self.status = ScanStatus.UPLOADED
        self.confirmed_values: dict[str, Any] | None = None

    @workflow.signal
    def confirm_values(self, values: dict[str, Any]) -> None:
        self.confirmed_values = values

    @workflow.query
    def current_status(self) -> str:
        return self.status

    async def _update(self, scan: ScanInput, status: ScanStatus, **fields: Any) -> None:
        self.status = status
        await workflow.execute_activity(
            Activity.RECORD_SCAN_UPDATE,
            ScanUpdate(scan_id=scan.scan_id, status=status, **fields),
            task_queue=TaskQueue.SCAN,
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=RetryPolicy(maximum_attempts=10),
        )

    @workflow.run
    async def run(self, scan: ScanInput) -> str:
        values = scan.values or await self._read_sheet(scan)
        if values is None:
            return self.status

        await self._update(scan, ScanStatus.CALCULATING, values=values, flags=[])
        adaptive = workflow.patched(ADAPTIVE_PLANS)
        adaptation = await self._adaptation(scan) if adaptive else Adaptation()
        nutrition = await workflow.execute_activity(
            Activity.CALCULATE_NUTRITION,
            NutritionInput(values=values, answers=scan.answers, adjustment_percent=adaptation.adjustment_percent),
            task_queue=TaskQueue.NUTRITION,
            result_type=dict,
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=QUICK_RETRY,
        )

        if not scan.ai_plan:  # nothing leaves our own services without the user's permission
            await self._update(scan, ScanStatus.COMPLETED, nutrition=nutrition)
            return ScanStatus.COMPLETED

        await self._update(scan, ScanStatus.PLANNING, nutrition=nutrition)
        allowed = await self._allowed_exercises(scan) if adaptive else None
        try:
            result = await workflow.execute_activity(
                Activity.GENERATE_PLAN,
                PlanInput(
                    scan_id=scan.scan_id,
                    values=values,
                    answers=scan.answers,
                    nutrition=nutrition,
                    allowed_exercises=allowed,
                ),
                task_queue=TaskQueue.PLANNER,
                result_type=PlanResult,
                start_to_close_timeout=timedelta(minutes=8),
                schedule_to_close_timeout=PLAN_DEADLINE,
                retry_policy=PLAN_RETRY,
            )
        except ActivityError:
            result = PlanResult(error="We couldn't create your plan right now. Please try again later.")

        await self._update(scan, ScanStatus.COMPLETED, plan=result.plan, plan_error=result.error)
        return ScanStatus.COMPLETED

    async def _read_sheet(self, scan: ScanInput) -> dict[str, Any] | None:
        """Read the values from the sheet. None when that failed or the user never confirmed them."""
        try:
            await self._update(scan, ScanStatus.PREPROCESSING)
            prepared = await workflow.execute_activity(
                Activity.PREPARE_SHEET,
                PrepareInput(scan_id=scan.scan_id, object_key=scan.object_key),
                task_queue=TaskQueue.PREPROCESSING,
                result_type=PrepareResult,
                start_to_close_timeout=timedelta(minutes=2),
                retry_policy=READ_RETRY,
            )
            await self._update(scan, ScanStatus.EXTRACTING, source=prepared.source)
            extracted = await workflow.execute_activity(
                Activity.EXTRACT_VALUES,
                ExtractInput(scan_id=scan.scan_id, prepared=prepared),
                task_queue=TaskQueue.EXTRACTION_TEXT if prepared.text_key else TaskQueue.EXTRACTION,
                result_type=ExtractResult,
                start_to_close_timeout=timedelta(minutes=3),
                retry_policy=READ_RETRY,
            )
        except ActivityError as error:
            await self._update(scan, ScanStatus.FAILED, error=user_message(error))
            return None

        values = extracted.values
        # photos are right about 84% of the time, so a person checks them; clean PDFs were 45/45
        if extracted.flags or prepared.source != "pdf" or scan.always_confirm:
            await self._update(scan, ScanStatus.NEEDS_CONFIRMATION, values=values, flags=extracted.flags)
            try:
                await workflow.wait_condition(lambda: self.confirmed_values is not None, timeout=CONFIRM_TIMEOUT)
            except TimeoutError:
                await self._update(scan, ScanStatus.EXPIRED)
                return None
            values = self.confirmed_values or values
        return values

    async def _adaptation(self, scan: ScanInput) -> Adaptation:
        """Ask the progress service how earlier plans worked. If it is down, plan without adapting."""
        try:
            return await workflow.execute_activity(
                Activity.GET_ADAPTATION,
                AdaptationInput(user_id=scan.user_id, goal=scan.answers["goal"]),
                task_queue=TaskQueue.PROGRESS,
                result_type=Adaptation,
                start_to_close_timeout=timedelta(seconds=20),
                retry_policy=QUICK_RETRY,
            )
        except ActivityError:
            workflow.logger.warning("progress service unavailable; planning without adaptation")
            return Adaptation(reason="unavailable")

    async def _allowed_exercises(self, scan: ScanInput) -> list[str] | None:
        """The catalog's current list (admins can switch exercises off). If it is down, use the bundled one."""
        try:
            return await workflow.execute_activity(
                Activity.LIST_ALLOWED_EXERCISES,
                ExercisesInput(equipment=scan.answers["equipment"], experience=scan.answers["experience"]),
                task_queue=TaskQueue.CATALOG,
                result_type=list[str],
                start_to_close_timeout=timedelta(seconds=20),
                retry_policy=QUICK_RETRY,
            )
        except ActivityError:
            workflow.logger.warning("catalog service unavailable; using the bundled exercise list")
            return None
