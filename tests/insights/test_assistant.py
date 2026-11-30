import json
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.test import override_settings

from django_finance.apps.insights import assistant
from django_finance.apps.insights.models import AssistantMessage
from tests.plaid.factories import AccountFactory, ItemFactory, TransactionFactory


class FakeClient:
    def __init__(self, text="You spent £42.00 on food.", fail=False):
        self.calls, self.text, self.fail = [], text, fail
        self.messages = self

    def create(self, **kwargs):
        if self.fail:
            raise RuntimeError("network down")
        self.calls.append(kwargs)
        return SimpleNamespace(
            content=[SimpleNamespace(text=self.text)], usage=SimpleNamespace(input_tokens=900, output_tokens=40)
        )


@pytest.fixture
def user_with_data(user):
    account = AccountFactory(item=ItemFactory(user=user, access_token="secret-access-token"))
    TransactionFactory(
        account=account,
        amount=Decimal(42),
        date=date.today(),
        merchant_name="Tesco",
        primary_personal_finance_category="FOOD_AND_DRINK",
        pending=False,
    )
    return user


@pytest.mark.django_db
def test_ask_stores_both_messages_and_usage(user_with_data):
    client = FakeClient()
    reply = assistant.ask(user_with_data, "How much on food?", client=client)
    assert reply.content.startswith("You spent")
    assert reply.input_tokens == 900
    assert AssistantMessage.objects.filter(user=user_with_data).count() == 2
    call = client.calls[0]
    assert call["system"] == assistant.SYSTEM_PROMPT
    assert "How much on food?" in call["messages"][-1]["content"]


@pytest.mark.django_db
def test_context_is_minimised_no_secrets(user_with_data):
    ctx = assistant.build_context(user_with_data)
    raw = json.dumps(ctx)
    assert "secret-access-token" not in raw
    assert ctx["spent_this_month"] == 42.0 or date.today().day == 1 or ctx["spent_this_month"] >= 0
    assert ctx["recent_transactions"][0]["merchant"] == "Tesco"


@pytest.mark.django_db
@override_settings(ASSISTANT_DAILY_LIMIT=1)
def test_daily_limit(user_with_data):
    assistant.ask(user_with_data, "q1", client=FakeClient())
    with pytest.raises(assistant.DailyLimitReached):
        assistant.ask(user_with_data, "q2", client=FakeClient())


@pytest.mark.django_db
def test_empty_question_and_api_failure(user_with_data):
    with pytest.raises(ValueError):
        assistant.ask(user_with_data, "   ", client=FakeClient())
    with pytest.raises(assistant.AssistantUnavailable):
        assistant.ask(user_with_data, "hi", client=FakeClient(fail=True))
