"""
Service layer: the only place where the insights feature touches the database, e-mail and the
external Anthropic API. Views and Celery tasks call these functions; the algorithms live in
``engines`` (Separation of Concerns / layered architecture).
"""

import logging
from datetime import date, timedelta
from decimal import Decimal

from django.core.mail import send_mail
from django.db import IntegrityError
from django.db.models import Sum

from django_finance.apps.insights.engines import TxnRecord
from django_finance.apps.insights.engines import budgets as budget_engine
from django_finance.apps.insights.models import Budget, BudgetAlert
from django_finance.apps.plaid.models import Transaction

logger = logging.getLogger(__name__)


def user_transactions(user, since: date | None = None) -> list[TxnRecord]:
    qs = Transaction.objects.filter(account__item__user=user, amount__isnull=False, pending=False)
    if since:
        qs = qs.filter(date__gte=since)
    return [
        TxnRecord(
            id=t["id"],
            date=t["date"],
            amount=Decimal(t["amount"]).quantize(Decimal("0.01")),
            merchant=t["merchant_name"] or t["name"] or "Unknown",
            category=t["primary_personal_finance_category"] or "OTHER",
        )
        for t in qs.values("id", "date", "amount", "merchant_name", "name", "primary_personal_finance_category")
    ]


def month_spend_by_category(user, today: date) -> dict[str, Decimal]:
    start = today.replace(day=1)
    rows = (
        Transaction.objects.filter(account__item__user=user, date__gte=start, date__lte=today, amount__gt=0)
        .values("primary_personal_finance_category")
        .annotate(total=Sum("amount"))
    )
    return {(r["primary_personal_finance_category"] or "OTHER"): Decimal(r["total"]) for r in rows}


def budget_statuses(user, today: date | None = None):
    today = today or date.today()
    spend = month_spend_by_category(user, today)
    out = []
    for b in Budget.objects.filter(user=user):
        status = budget_engine.evaluate(
            b.monthly_limit, spend.get(b.category, Decimal(0)), b.alert_threshold, today, b.category
        )
        out.append((b, status))
    return out


def check_budgets(user, today: date | None = None) -> list[BudgetAlert]:
    """Create alerts for newly crossed thresholds and e-mail the user. Safe to call repeatedly."""
    today = today or date.today()
    month = today.strftime("%Y-%m")
    created = []
    for budget, status in budget_statuses(user, today):
        if status.level is None:
            continue
        levels = ["WARNING", "EXCEEDED"] if status.level == "EXCEEDED" else ["WARNING"]
        for level in levels:
            try:
                alert, is_new = BudgetAlert.objects.get_or_create(
                    budget=budget, month=month, level=level, defaults={"spent": status.spent}
                )
            except IntegrityError:  # concurrent worker created it first
                continue
            if not is_new:
                continue
            created.append(alert)
            if budget.email_alerts and level == status.level:
                _send_budget_email(user, budget, status)
    return created


def _send_budget_email(user, budget, status):
    verb = "has gone over" if status.level == "EXCEEDED" else f"has reached {status.percent:.0f}% of"
    try:
        send_mail(
            subject=f"Budget alert: {budget.get_category_display()}",
            message=(
                f"Hi,\n\nYour {budget.get_category_display()} spending {verb} your monthly budget.\n"
                f"Spent: £{status.spent} of £{status.limit}. At this rate you will spend about "
                f"£{status.projected} this month.\n\n- Django Finance Plus"
            ),
            from_email=None,
            recipient_list=[user.email],
            fail_silently=False,
        )
    except Exception:  # e-mail failure must never break transaction syncing
        logger.exception("Could not send budget alert e-mail to user %s", user.pk)


def recent_window(days: int = 365) -> date:
    return date.today() - timedelta(days=days)


def add_manual_transaction(user, *, kind: str, merchant: str, amount: Decimal, category: str, on: date):
    """Store a hand-entered transaction in a per-user 'Manual entries' account, then re-check budgets."""
    import uuid

    from django_finance.apps.plaid.models import Account, Item

    item, _ = Item.objects.get_or_create(
        user=user,
        item_id=f"manual-{user.pk}",
        defaults={
            "access_token": f"manual-{user.pk}",
            "institution_id": "manual",
            "institution_name": "Manual entries",
            "status": "GOOD",
        },
    )
    account, _ = Account.objects.get_or_create(
        item=item,
        account_id=f"manual-acc-{user.pk}",
        defaults={
            "name": "Manual entries",
            "account_type": "depository",
            "current_balance": Decimal("0"),
            "iso_currency_code": "GBP",
        },
    )
    signed = amount if kind == "spend" else -amount  # Plaid convention: spending is positive
    txn = Transaction.objects.create(
        account=account,
        transaction_id=f"manual-{uuid.uuid4().hex}",
        amount=signed,
        iso_currency_code="GBP",
        location={},
        name=merchant,
        merchant_name=merchant,
        pending=False,
        date=on,
        primary_personal_finance_category="INCOME" if kind == "income" else category,
    )
    check_budgets(user, today=max(on, date.today()))
    return txn
