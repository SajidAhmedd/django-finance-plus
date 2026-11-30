from datetime import date, timedelta
from decimal import Decimal

from django_finance.apps.insights.engines import TxnRecord

_counter = iter(range(1, 10**6))


def txn(d, amount, merchant="Shop", category="GENERAL_MERCHANDISE"):
    return TxnRecord(next(_counter), d, Decimal(str(amount)), merchant, category)


def monthly(merchant, amount, months=6, start=date(2026, 1, 5), category="ENTERTAINMENT"):
    out, d = [], start
    for _ in range(months):
        out.append(txn(d, amount, merchant, category))
        d = (d.replace(day=1) + timedelta(days=32)).replace(day=start.day)
    return out
