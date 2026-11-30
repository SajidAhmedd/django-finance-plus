from datetime import date, timedelta

import pytest

from django_finance.apps.insights.engines.anomalies import detect_anomalies, modified_z_scores

from .helpers import txn

pytestmark = pytest.mark.unit
D = date(2026, 3, 1)


def _food(amounts):
    return [txn(D + timedelta(days=i), a, f"Cafe {i % 3}", "FOOD_AND_DRINK") for i, a in enumerate(amounts)]


def test_modified_z_score_flags_outlier():
    scores = modified_z_scores([10, 11, 9, 10, 12, 10, 200])
    assert scores[-1] > 3.5
    assert all(abs(s) < 3.5 for s in scores[:-1])


def test_identical_values_do_not_divide_by_zero():
    assert modified_z_scores([5, 5, 5, 5]) == [0, 0, 0, 0]
    assert modified_z_scores([5, 5, 5, 5, 50])[-1] > 3.5


def test_category_outlier_detected_with_explanation():
    txns = _food([8, 9, 10, 11, 9, 10, 210])
    result = detect_anomalies(txns)
    assert len(result) == 1
    assert result[0].reason == "category_outlier"
    assert "210.00" in result[0].explanation


def test_large_payment_is_normal_in_its_own_category():
    rent = [txn(D + timedelta(days=30 * i), 950, "Landlord", "RENT_AND_UTILITIES") for i in range(6)]
    assert detect_anomalies(rent + _food([8, 9, 10, 11, 9, 10])) == []


def test_first_large_payment_to_new_merchant():
    txns = _food([8, 9, 10]) + [txn(D + timedelta(days=9), 780, "Gucci", "GENERAL_MERCHANDISE")]
    reasons = {a.reason for a in detect_anomalies(txns)}
    assert "first_large_merchant" in reasons


def test_duplicate_charge_detected():
    t1 = txn(D, "24.99", "PureGym", "PERSONAL_CARE")
    t2 = txn(D, "24.99", "PureGym", "PERSONAL_CARE")
    assert [a.reason for a in detect_anomalies([t1, t2])] == ["duplicate"]


def test_income_is_ignored_and_empty_input():
    assert detect_anomalies([txn(D, -5000, "Salary", "INCOME")]) == []
    assert detect_anomalies([]) == []


def test_first_payment_to_regular_payee_is_not_flagged():
    rent = [txn(D + timedelta(days=30 * i), 950, "Landlord", "RENT_AND_UTILITIES") for i in range(3)]
    assert detect_anomalies(_food([8, 9, 10]) + rent) == []
