"""Regression tests for issues found on the live demo (December 2026)."""

from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.test import override_settings
from django.urls import reverse

from django_finance.apps.insights import assistant
from django_finance.apps.insights.models import Budget, BudgetAlert
from django_finance.apps.plaid.models import Item, Transaction
from tests.insights.test_assistant import FakeClient
from tests.plaid.factories import ItemFactory


@pytest.mark.django_db
def test_demo_bank_can_be_removed_without_plaid(login):
    client, user = login()
    item = ItemFactory(user=user, item_id="demo-item-1")
    resp = client.delete(reverse("remove_item", args=[item.pk]))
    assert resp.status_code == 200
    assert not Item.objects.filter(pk=item.pk).exists()


@pytest.mark.django_db
def test_real_bank_kept_when_plaid_fails(login, mocker):
    client, user = login()
    item = ItemFactory(user=user, item_id="real-item")
    mocker.patch("django_finance.apps.plaid.views.plaid_config.client.item_remove", side_effect=RuntimeError("down"))
    resp = client.delete(reverse("remove_item", args=[item.pk]))
    assert resp.status_code == 200  # error handled, page re-rendered (no swallowed exception)
    assert Item.objects.filter(pk=item.pk).exists()


@pytest.mark.django_db
def test_cannot_remove_another_users_bank(login, create_user):
    other = create_user("x@example.com")
    item = ItemFactory(user=other, item_id="demo-item-x")
    client, _ = login()
    assert client.delete(reverse("remove_item", args=[item.pk])).status_code == 404
    assert Item.objects.filter(pk=item.pk).exists()


@pytest.mark.django_db
@override_settings(PLAID_CLIENT_ID=None, PLAID_SECRET=None)
def test_link_token_explains_missing_plaid_keys(login):
    client, _ = login()
    resp = client.post(reverse("create_link_token"), data="{}", content_type="application/json")
    assert resp.status_code == 503
    assert "not configured" in resp.json()["error"]


@pytest.mark.django_db
def test_manual_spend_and_income(login):
    client, user = login()
    url = reverse("add_transaction")
    today = date.today().isoformat()
    client.post(
        url, {"kind": "spend", "merchant": "Tesco", "amount": "25.50", "category": "FOOD_AND_DRINK", "date": today}
    )
    client.post(url, {"kind": "income", "merchant": "Salary", "amount": "1000", "category": "INCOME", "date": today})
    amounts = sorted(Transaction.objects.filter(account__item__user=user).values_list("amount", flat=True))
    assert amounts == [Decimal("-1000.00"), Decimal("25.50")]
    assert Item.objects.filter(user=user, item_id__startswith="manual-").count() == 1


@pytest.mark.django_db
def test_manual_spend_triggers_budget_alert(login):
    client, user = login()
    Budget.objects.create(user=user, category="FOOD_AND_DRINK", monthly_limit=Decimal("50"))
    client.post(
        reverse("add_transaction"),
        {
            "kind": "spend",
            "merchant": "Tesco",
            "amount": "60",
            "category": "FOOD_AND_DRINK",
            "date": date.today().isoformat(),
        },
    )
    assert BudgetAlert.objects.filter(budget__user=user, level="EXCEEDED").exists()


@pytest.mark.django_db
def test_manual_transaction_rejects_future_date(login):
    client, user = login()
    resp = client.post(
        reverse("add_transaction"),
        {
            "kind": "spend",
            "merchant": "X",
            "amount": "5",
            "category": "OTHER",
            "date": (date.today() + timedelta(days=3)).isoformat(),
        },
    )
    assert "cannot be in the future" in resp.content.decode()
    assert not Transaction.objects.exists()


class ThinkingOnlyClient(FakeClient):
    def create(self, **kwargs):
        return SimpleNamespace(
            content=[SimpleNamespace(type="thinking", thinking="...")],
            stop_reason="max_tokens",
            usage=SimpleNamespace(input_tokens=1, output_tokens=1),
        )


@pytest.mark.django_db
def test_empty_reply_gives_helpful_message(user):
    msg = assistant.ask(user, "How can I save 1000 pounds?", client=ThinkingOnlyClient())
    assert "shorter way" in msg.content


@pytest.mark.django_db
def test_context_includes_balances_and_averages(user):
    ItemFactory(user=user)
    ctx = assistant.build_context(user)
    assert "account_balances" in ctx and "average_monthly_income" in ctx


def test_prompt_allows_saving_advice():
    assert "saving guidance" in assistant.SYSTEM_PROMPT
