"""
Pure-Python analytics engines.

Each engine works on plain ``TxnRecord`` objects rather than Django models. This keeps the
algorithms independent of the database (Dependency Inversion), makes them fast to unit test
and lets them be reused by the web views, the Celery tasks and the AI assistant.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class TxnRecord:
    """A minimal, framework-free view of a transaction.

    ``amount`` follows the Plaid convention: positive = money out (spending),
    negative = money in (income).
    """

    id: int
    date: date
    amount: Decimal
    merchant: str
    category: str

    @property
    def is_spending(self) -> bool:
        return self.amount > 0


def normalise_merchant(name: str) -> str:
    """Normalise a merchant string so that 'NETFLIX.COM 1234' and 'Netflix' group together."""
    cleaned = "".join(ch if ch.isalpha() or ch == " " else " " for ch in (name or "").lower())
    stop = {"com", "co", "uk", "ltd", "inc", "www", "payment", "pos", "debit", "card"}
    words = [w for w in cleaned.split() if w not in stop and len(w) > 1]
    return " ".join(words[:2]) or "unknown"
