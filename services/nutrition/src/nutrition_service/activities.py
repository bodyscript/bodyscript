from temporalio import activity

from bodyscript_contracts import NutritionInput
from bodyscript_contracts.queues import Activity
from bodyscript_core.nutrition import nutrition_targets


@activity.defn(name=Activity.CALCULATE_NUTRITION)
def calculate(job: NutritionInput) -> dict:
    """Daily targets from the measured BMR and lean mass, adapted to progress (never below BMR)."""
    values, answers = job.values, job.answers
    return nutrition_targets(
        values["bmr_kcal"], values["ffm_kg"], answers["activity"], answers["goal"], job.adjustment_percent
    )
