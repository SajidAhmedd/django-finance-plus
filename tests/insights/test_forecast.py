from datetime import date

import pytest

from django_finance.apps.insights.engines.forecast import backtest, forecast_next_month, holt_forecast, monthly_totals

from .helpers import txn

pytestmark = pytest.mark.unit


def _series(values, start_year=2026):
    return [txn(date(start_year, i + 1, 10), v, "Tesco", "FOOD_AND_DRINK") for i, v in enumerate(values)]


def test_monthly_totals_fill_gaps_with_zero():
    txns = [txn(date(2026, 1, 3), 10), txn(date(2026, 3, 3), 30), txn(date(2026, 3, 9), -100)]
    assert monthly_totals(txns) == [("2026-01", 10.0), ("2026-02", 0.0), ("2026-03", 30.0)]


def test_holt_follows_linear_trend():
    pred, _ = holt_forecast([100, 110, 120, 130, 140, 150])
    assert 155 <= pred <= 165


def test_forecast_uses_holt_with_enough_history():
    fc = forecast_next_month(_series([100, 110, 120, 130, 140, 150]))
    assert fc.method == "holt"
    assert fc.month == "2026-07"
    assert fc.lower <= fc.predicted <= fc.upper


def test_forecast_falls_back_to_average_and_handles_year_end():
    fc = forecast_next_month([txn(date(2025, 11, 1), 100), txn(date(2025, 12, 1), 200)])
    assert fc.method == "average" and fc.predicted == 150 and fc.month == "2026-01"
    assert forecast_next_month([]) is None


def test_forecast_never_negative():
    pred, _ = holt_forecast([300, 200, 100, 10])
    assert pred >= 0


def test_backtest_beats_naive_on_trending_series():
    result = backtest([100, 112, 119, 133, 141, 150, 163, 170, 184, 190])
    assert result["n"] == 7
    assert result["holt_mae"] < result["naive_mae"]
