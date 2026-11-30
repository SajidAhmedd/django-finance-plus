from datetime import date
from decimal import Decimal

import pytest
from django.core import mail

from django_finance.apps.insights.engines.budgets import days_in_month, evaluate
from django_finance.apps.insights.models import Budget, BudgetAlert
from django_finance.apps.insights.services import budget_statuses, check_budgets
from tests.plaid.factories import AccountFactory, ItemFactory, TransactionFactory

TODAY = date(2026, 12, 10)


@pytest.mark.unit
@pytest.mark.parametrize(
    "spent,level", [("50", None), ("80", "WARNING"), ("99.99", "WARNING"), ("100", "EXCEEDED"), ("150", "EXCEEDED")]
)
def test_evaluate_levels(spent, level):
    s = evaluate(Decimal(100), Decimal(spent), 80, TODAY)
    assert s.level == level


@pytest.mark.unit
def test_projection_and_days_in_month():
    s = evaluate(Decimal(300), Decimal(100), 80, TODAY)
    assert s.projected == Decimal("310.00")  # 100 / 10 days * 31
    assert days_in_month(date(2028, 2, 1)) == 29


def _spend(user, amount, category="FOOD_AND_DRINK", d=TODAY):
    account = AccountFactory(item=ItemFactory(user=user))
    TransactionFactory(
        account=account, amount=Decimal(amount), date=d, primary_personal_finance_category=category, pending=False
    )


@pytest.mark.django_db
def test_alerts_created_once_and_email_sent(user):
    Budget.objects.create(user=user, category="FOOD_AND_DRINK", monthly_limit=Decimal(100))
    _spend(user, "85")
    assert [a.level for a in check_budgets(user, TODAY)] == ["WARNING"]
    assert len(mail.outbox) == 1 and "Food" in mail.outbox[0].subject
    assert check_budgets(user, TODAY) == []  # idempotent
    _spend(user, "30")
    assert [a.level for a in check_budgets(user, TODAY)] == ["EXCEEDED"]
    assert BudgetAlert.objects.count() == 2 and len(mail.outbox) == 2


@pytest.mark.django_db
def test_income_and_other_months_not_counted(user):
    Budget.objects.create(user=user, category="FOOD_AND_DRINK", monthly_limit=Decimal(100))
    _spend(user, "-500")
    _spend(user, "90", d=date(2026, 11, 20))
    ((_, status),) = budget_statuses(user, TODAY)
    assert status.spent == Decimal("0.00") and status.level is None
