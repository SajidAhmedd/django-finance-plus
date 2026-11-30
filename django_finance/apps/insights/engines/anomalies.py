"""
F3 - Unusual-transaction (anomaly) detection.

Uses the *modified z-score* of Iglewicz and Hoaglin (1993), which replaces the mean and
standard deviation with the median and the Median Absolute Deviation (MAD). Unlike the
ordinary z-score, this is robust: one very large payment does not inflate the spread and
hide itself.

    M_i = 0.6745 * (x_i - median) / MAD

A transaction is flagged when M_i > ``THRESHOLD`` (3.5 is the value recommended by
Iglewicz and Hoaglin). Each transaction is compared with the user's *own history in the same
category*, so a £900 rent payment is normal while a £900 restaurant bill is not.

Two extra rules cover cases where there is not enough history for statistics:
* ``first_large_merchant``: a one-off payment to a merchant that is larger than
  ``LARGE_MULTIPLE`` x the user's median spend (merchants paid repeatedly are excluded).
* ``duplicate``: same merchant and same amount on the same day (possible double charge).
"""

from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal
from statistics import median

from . import TxnRecord, normalise_merchant

THRESHOLD = 3.5
MIN_HISTORY = 5
LARGE_MULTIPLE = 5


@dataclass
class Anomaly:
    transaction: TxnRecord
    reason: str
    score: float
    explanation: str


def modified_z_scores(values: list[float]) -> list[float]:
    med = median(values)
    mad = median([abs(v - med) for v in values])
    if mad == 0:
        # All (or most) values identical: anything different is infinitely unusual,
        # so fall back to the mean absolute deviation to stay finite.
        mean_ad = sum(abs(v - med) for v in values) / len(values)
        if mean_ad == 0:
            return [0.0 for _ in values]
        return [(v - med) / (1.253314 * mean_ad) for v in values]
    return [0.6745 * (v - med) / mad for v in values]


def detect_anomalies(transactions: list[TxnRecord], threshold: float = THRESHOLD) -> list[Anomaly]:
    spending = [t for t in transactions if t.is_spending]
    found: dict[int, Anomaly] = {}

    # Rule 1: statistical outliers within each category
    by_category: dict[str, list[TxnRecord]] = defaultdict(list)
    for t in spending:
        by_category[t.category or "OTHER"].append(t)
    for category, txns in by_category.items():
        if len(txns) < MIN_HISTORY:
            continue
        scores = modified_z_scores([float(t.amount) for t in txns])
        cat_median = median([float(t.amount) for t in txns])
        for t, z in zip(txns, scores, strict=True):
            if z > threshold:
                found[t.id] = Anomaly(
                    t,
                    "category_outlier",
                    round(z, 2),
                    f"£{t.amount:.2f} is far above your usual {category.replace('_', ' ').lower()} "
                    f"spend (typical £{cat_median:.2f}).",
                )

    # Rule 2: unusually large first payment to a new merchant
    if spending:
        overall_median = Decimal(str(median([float(t.amount) for t in spending])))
        seen: set[str] = set()
        counts = Counter(normalise_merchant(t.merchant) for t in spending)
        for t in sorted(spending, key=lambda x: x.date):
            key = normalise_merchant(t.merchant)
            # A merchant paid repeatedly (e.g. rent) became an established payee, so its first
            # payment is not suspicious in hindsight. Only one-off large payments are flagged.
            if key not in seen and counts[key] == 1 and overall_median and t.amount > overall_median * LARGE_MULTIPLE:
                found.setdefault(
                    t.id,
                    Anomaly(
                        t,
                        "first_large_merchant",
                        float(round(t.amount / overall_median, 2)),
                        f"First payment to {t.merchant} and {t.amount / overall_median:.1f}x your typical spend.",
                    ),
                )
            seen.add(key)

    # Rule 3: possible duplicate charges
    seen_keys: dict[tuple, TxnRecord] = {}
    for t in spending:
        k = (normalise_merchant(t.merchant), t.amount, t.date)
        if k in seen_keys:
            found.setdefault(
                t.id,
                Anomaly(
                    t,
                    "duplicate",
                    1.0,
                    f"Possible double charge: two £{t.amount:.2f} payments to {t.merchant} on {t.date}.",
                ),
            )
        else:
            seen_keys[k] = t

    return sorted(found.values(), key=lambda a: a.transaction.date, reverse=True)
