from datetime import date

import pytest

from django_finance.apps.insights.engines.forecast import (
    backtest,
    forecast_next_month,
    holt_forecast,
    monthly_totals,
    ses_forecast,
)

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


def test_forecast_uses_ses_by_default():
    fc = forecast_next_month(_series([100, 110, 120, 130, 140, 150]))
    assert fc.method == "ses"
    assert fc.month == "2026-07"
    assert fc.lower <= fc.predicted <= fc.upper


def test_holt_used_only_with_long_history():
    txns = [txn(date(2024 + i // 12, i % 12 + 1, 5), 100 + 5 * i, "Tesco", "FOOD_AND_DRINK") for i in range(24)]
    assert forecast_next_month(txns).method == "holt"


def test_ses_smooths_noise():
    pred, errs = ses_forecast([100, 300, 100, 300, 100, 300])
    assert 150 < pred < 250 and len(errs) == 5


def test_partial_first_month_is_dropped():
    txns = [txn(date(2026, 1, 25), 5)] + _series([100, 100, 100, 100])[1:] + [txn(date(2026, 5, 10), 100)]
    assert monthly_totals(txns)[0][0] == "2026-02"


def test_forecast_falls_back_to_average_and_handles_year_end():
    fc = forecast_next_month([txn(date(2025, 11, 1), 100), txn(date(2025, 12, 1), 200)])
    assert fc.method == "average" and fc.predicted == 150 and fc.month == "2026-01"
    assert forecast_next_month([]) is None


def test_forecast_never_negative():
    pred, _ = holt_forecast([300, 200, 100, 10])
    assert pred >= 0


def test_backtest_reports_all_methods():
    noisy = [100, 140, 95, 150, 105, 145, 98, 152, 102, 148]
    result = backtest(noisy)
    assert result["n"] == 7
    assert result["ses_mae"] < result["naive_mae"]  # smoothing beats naive on noisy data
    assert result["ses_improvement_pct"] > 0
    trending = backtest([100, 112, 119, 133, 141, 150, 163, 170, 184, 190])
    assert trending["holt_mae"] < trending["naive_mae"]  # Holt wins when there is a real trend


def test_horizon_skips_current_month():
    fc = forecast_next_month(_series([100, 110, 120, 130, 140, 150]), horizon=2)
    assert fc.month == "2026-08"
