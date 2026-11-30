from datetime import date, timedelta
from decimal import Decimal

import pytest

from django_finance.apps.insights.engines import normalise_merchant
from django_finance.apps.insights.engines.subscriptions import detect_subscriptions, total_monthly_cost

from .helpers import monthly, txn

pytestmark = pytest.mark.unit


def test_detects_monthly_subscription():
    subs = detect_subscriptions(monthly("Netflix", "10.99"))
    assert len(subs) == 1
    s = subs[0]
    assert s.cadence == "monthly"
    assert s.typical_amount == Decimal("10.99")
    assert s.monthly_cost == Decimal("10.99")
    assert s.next_expected > s.last_date


def test_detects_weekly_and_normalises_cost():
    start = date(2026, 1, 1)
    txns = [txn(start + timedelta(days=7 * i), "5.00", "Gym Class") for i in range(8)]
    s = detect_subscriptions(txns)[0]
    assert s.cadence == "weekly"
    assert s.monthly_cost == Decimal("21.65")  # 5 * 4.33


def test_merchant_name_variants_are_grouped():
    txns = monthly("NETFLIX.COM 8812", "10.99")[:3] + monthly("Netflix", "10.99", start=date(2026, 4, 5))[:3]
    assert len(detect_subscriptions(txns)) == 1
    assert normalise_merchant("NETFLIX.COM 8812") == normalise_merchant("netflix")


def test_irregular_payments_are_not_subscriptions():
    base = date(2026, 1, 1)
    txns = [txn(base + timedelta(days=d), "10", "Corner Shop") for d in (0, 3, 40, 41, 90, 150)]
    assert detect_subscriptions(txns) == []


def test_variable_amounts_are_rejected():
    txns = monthly("Tesco", "10")
    txns = [
        t.__class__(t.id, t.date, Decimal(a), t.merchant, t.category)
        for t, a in zip(txns, ["10", "80", "25", "60", "5", "40"], strict=True)
    ]
    assert detect_subscriptions(txns) == []


def test_needs_minimum_occurrences_and_ignores_income():
    assert detect_subscriptions(monthly("Netflix", "10.99", months=2)) == []
    assert detect_subscriptions(monthly("Salary", "-2000")) == []


def test_total_monthly_cost():
    subs = detect_subscriptions(monthly("Netflix", "10.99") + monthly("Spotify", "11.99", start=date(2026, 1, 12)))
    assert total_monthly_cost(subs) == Decimal("22.98")
