from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest

from progress_service import analysis

START = datetime(2026, 9, 1, tzinfo=UTC)


@dataclass
class P:
    days: int
    bfm_kg: float
    smm_kg: float = 30.0
    weight_kg: float = 80.0
    pbf_percent: float = 25.0
    goal: str = "lose_fat"
    adjustment_percent: int = 0

    @property
    def measured_at(self) -> datetime:
        return START + timedelta(days=self.days)


def adapt(points, goal="lose_fat", now_days=None):
    now = START + timedelta(days=(now_days if now_days is not None else points[-1].days + 1))
    return analysis.adaptation(points, goal, now)


def test_one_scan_is_not_enough():
    assert adapt([P(0, 20)]).reason == "not_enough_data"
    assert adapt([P(0, 20)]).adjustment_percent == 0


@pytest.mark.parametrize(
    ("before", "after", "goal", "expected"),
    [
        (P(0, 20), P(28, 20.4), "lose_fat", (-5, "fat_not_dropping")),
        (P(0, 20), P(28, 18.5), "lose_fat", (0, "on_track")),
        (P(0, 20), P(14, 17.0), "lose_fat", (5, "losing_too_fast")),
        (P(0, 20, smm_kg=30), P(28, 18.5, smm_kg=29.0), "lose_fat", (5, "losing_muscle")),
        (
            P(0, 15, goal="gain_muscle"),
            P(28, 15.2, smm_kg=29.8, goal="gain_muscle"),
            "gain_muscle",
            (5, "muscle_not_growing"),
        ),
        (
            P(0, 15, goal="gain_muscle"),
            P(28, 18.0, smm_kg=31.0, goal="gain_muscle"),
            "gain_muscle",
            (-5, "gaining_fat_too_fast"),
        ),
        (P(0, 15, goal="gain_muscle"), P(28, 15.5, smm_kg=30.8, goal="gain_muscle"), "gain_muscle", (0, "on_track")),
        (P(0, 15, goal="maintain"), P(28, 16, weight_kg=82.0, goal="maintain"), "maintain", (-5, "weight_rising")),
        (P(0, 15, goal="maintain"), P(28, 15, weight_kg=78.0, goal="maintain"), "maintain", (5, "weight_falling")),
    ],
)
def test_rules(before, after, goal, expected):
    result = adapt([before, after], goal)
    assert (result.adjustment_percent, result.reason) == expected


def test_adjustments_add_up_but_stay_within_ten_percent():
    a, b = P(0, 20), P(28, 20.5, adjustment_percent=-10)
    assert adapt([a, b]).adjustment_percent == -10
    a, b = P(0, 20), P(28, 20.5, adjustment_percent=-5)
    assert adapt([a, b]).adjustment_percent == -10


def test_guards():
    assert adapt([P(0, 20), P(5, 22, adjustment_percent=-5)]).reason == "too_soon"
    assert adapt([P(0, 20), P(5, 22, adjustment_percent=-5)]).adjustment_percent == -5  # keep what we had
    assert adapt([P(0, 20), P(28, 22)], goal="gain_muscle").reason == "goal_changed"
    assert adapt([P(0, 20), P(28, 22)], now_days=400).reason == "too_old"


def test_insights_and_changes():
    assert analysis.insights([]) == []
    assert analysis.insights([P(0, 20)]) == [{"code": "first_scan"}]
    found = analysis.insights([P(0, 20, smm_kg=30), P(28, 18.8, smm_kg=30.6)])
    assert found == [{"code": "fat_down", "value": -1.2}, {"code": "muscle_up", "value": 0.6}]
    assert analysis.insights([P(0, 20), P(28, 20.1)]) == [{"code": "stable"}]
    previous, first = analysis.changes([P(0, 20), P(28, 19), P(56, 18.5)])
    assert previous["bfm_kg"] == -0.5
    assert first["bfm_kg"] == -1.5
