"""
F2 - Recurring subscription detector.

Algorithm
---------
1. Keep spending transactions only and group them by normalised merchant name.
2. For groups with at least ``MIN_OCCURRENCES`` payments, compute the gaps (in days)
   between consecutive payments and take the median gap.
3. Classify the median gap as weekly / monthly / yearly if it falls inside a tolerance
   window, and reject groups whose gaps are irregular (too many gaps outside the window).
4. Reject groups whose amounts vary too much (coefficient of variation > ``MAX_AMOUNT_CV``),
   because a subscription is normally a near-fixed price.
5. Report the cadence, typical amount, normalised monthly cost and next expected date.

Complexity is O(n log n) for n transactions (dominated by sorting).
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise
from statistics import mean, median, pstdev

from . import TxnRecord, normalise_merchant

MIN_OCCURRENCES = 3
MAX_AMOUNT_CV = 0.15
MIN_REGULAR_SHARE = 0.75

CADENCES = {
    # name: (expected days, tolerance days, payments per month)
    "weekly": (7, 2, Decimal("4.33")),
    "monthly": (30, 4, Decimal(1)),
    "yearly": (365, 15, Decimal(1) / Decimal(12)),
}


@dataclass
class Subscription:
    merchant: str
    display_name: str
    cadence: str
    typical_amount: Decimal
    monthly_cost: Decimal
    occurrences: int
    last_date: date
    next_expected: date
    confidence: float


def _classify_gap(gap: float):
    for name, (days, tol, _) in CADENCES.items():
        if abs(gap - days) <= tol:
            return name
    return None


def detect_subscriptions(transactions: list[TxnRecord]) -> list[Subscription]:
    groups: dict[str, list[TxnRecord]] = defaultdict(list)
    for t in transactions:
        if t.is_spending:
            groups[normalise_merchant(t.merchant)].append(t)

    results: list[Subscription] = []
    for key, txns in groups.items():
        if len(txns) < MIN_OCCURRENCES:
            continue
        txns.sort(key=lambda t: t.date)
        gaps = [(b.date - a.date).days for a, b in pairwise(txns)]
        gaps = [g for g in gaps if g > 0]  # ignore same-day duplicates
        if not gaps:
            continue
        cadence = _classify_gap(median(gaps))
        if cadence is None:
            continue
        expected, tol, per_month = CADENCES[cadence]
        regular = sum(1 for g in gaps if abs(g - expected) <= tol) / len(gaps)
        if regular < MIN_REGULAR_SHARE:
            continue

        amounts = [float(t.amount) for t in txns]
        avg = mean(amounts)
        cv = pstdev(amounts) / avg if avg else 1.0
        if cv > MAX_AMOUNT_CV:
            continue

        typical = Decimal(str(round(median(amounts), 2)))
        last = txns[-1].date
        confidence = round(min(1.0, regular * (1 - cv) * min(1.0, len(txns) / 6)), 2)
        results.append(
            Subscription(
                merchant=key,
                display_name=txns[-1].merchant,
                cadence=cadence,
                typical_amount=typical,
                monthly_cost=(typical * per_month).quantize(Decimal("0.01")),
                occurrences=len(txns),
                last_date=last,
                next_expected=last + timedelta(days=expected),
                confidence=confidence,
            )
        )
    return sorted(results, key=lambda s: s.monthly_cost, reverse=True)


def total_monthly_cost(subscriptions: list[Subscription]) -> Decimal:
    return sum((s.monthly_cost for s in subscriptions), Decimal(0))
