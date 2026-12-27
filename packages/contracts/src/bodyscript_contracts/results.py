"""What the apps see: questionnaire answers, InBody values, nutrition targets and the plan.

Stored as JSON; these models give the public API (and so the generated TypeScript client) exact types.
Every field the pipeline may leave out is optional, so older rows still load.
"""

from typing import Literal

from pydantic import BaseModel, Field

Activity = Literal["sedentary", "light", "moderate", "active", "very_active"]
Goal = Literal["lose_fat", "maintain", "gain_muscle"]
Experience = Literal["beginner", "intermediate"]
Equipment = Literal["gym", "home"]
Diet = Literal["none", "vegetarian", "vegan", "halal", "pescatarian"]
Allergy = Literal["nuts", "dairy", "eggs", "gluten", "fish", "shellfish", "soy"]


class Answers(BaseModel):
    activity: Activity
    goal: Goal
    experience: Experience
    equipment: Equipment
    diet: Diet = "none"
    days_per_week: int = Field(ge=2, le=6)
    injuries: str = "none"
    allergies: list[Allergy] = []


class SegmentalLean(BaseModel):
    """Lean mass of each body part, as a percentage of the normal value for this person."""

    left_arm: float | None = None
    right_arm: float | None = None
    trunk: float | None = None
    left_leg: float | None = None
    right_leg: float | None = None


class InBodyValues(BaseModel):
    height_cm: int | None = None
    weight_kg: float | None = None
    bfm_kg: float | None = None
    smm_kg: float | None = None
    pbf_percent: float | None = None
    ffm_kg: float | None = None
    bmr_kcal: int | None = None
    age: int | None = None
    gender: str | None = None
    segmental_lean: SegmentalLean | None = None
    weak_parts: list[str] = []


class NutritionTargets(BaseModel):
    tdee_kcal: int
    calories_kcal: int
    adjustment_percent: int = 0
    protein_g: int
    fat_g: int
    carbs_g: int


class PlanExercise(BaseModel):
    name: str
    sets: int
    reps: str
    images: list[str] = []
    instructions: list[str] = []


class PlanDay(BaseModel):
    day: int
    focus: str
    cardio: str | None = None
    exercises: list[PlanExercise]


class PlanMeal(BaseModel):
    meal: str
    food: str
    calories: int
    protein_g: int


class Plan(BaseModel):
    days: list[PlanDay]
    meals: list[PlanMeal]
    model: str | None = None
    attempts: int | None = None
