"""
F1 - Budget evaluation.

Pure function that, given a set of budgets and the month's spending, returns the status of
each budget and which alert levels have been crossed. Kept free of Django so it can be unit
tested without a database; the service layer (services.py) handles persistence and e-mail.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass
class BudgetStatus:
    category: str
    limit: Decimal
    spent: Decimal
    percent: float
    projected: Decimal
    level: str | None  # None, "WARNING" or "EXCEEDED"

    @property
    def remaining(self) -> Decimal:
        return self.limit - self.spent


def days_in_month(d: date) -> int:
    nxt = date(d.year + (d.month == 12), (d.month % 12) + 1, 1)
    return (nxt - date(d.year, d.month, 1)).days


def evaluate(limit: Decimal, spent: Decimal, threshold: int, today: date, category: str = "") -> BudgetStatus:
    percent = float(spent / limit * 100) if limit else 0.0
    # Linear projection to month end ("at this rate you will spend ...")
    projected = (spent / today.day * days_in_month(today)).quantize(Decimal("0.01")) if today.day else spent
    if percent >= 100:
        level = "EXCEEDED"
    elif percent >= threshold:
        level = "WARNING"
    else:
        level = None
    return BudgetStatus(category, limit, spent.quantize(Decimal("0.01")), round(percent, 1), projected, level)
