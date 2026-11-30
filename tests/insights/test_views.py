from decimal import Decimal

import pytest
from django.urls import reverse

from django_finance.apps.insights import assistant
from django_finance.apps.insights.models import Budget
from tests.insights.test_assistant import FakeClient


@pytest.mark.django_db
def test_budget_page_create_duplicate_and_delete(login):
    client, user = login()
    url = reverse("budgets")
    data = {"category": "TRANSPORTATION", "monthly_limit": "60", "alert_threshold": "80", "email_alerts": "on"}
    assert client.post(url, data).status_code == 302
    resp = client.post(url, data)
    assert "already have a budget" in resp.content.decode()
    budget = Budget.objects.get(user=user)
    assert client.get(url).status_code == 200
    client.post(reverse("budget_delete", args=[budget.pk]))
    assert not Budget.objects.exists()


@pytest.mark.django_db
def test_cannot_delete_another_users_budget(login, create_user):
    other = create_user("other@example.com")
    budget = Budget.objects.create(user=other, category="TRAVEL", monthly_limit=Decimal(10))
    client, _ = login()
    assert client.post(reverse("budget_delete", args=[budget.pk])).status_code == 404


@pytest.mark.django_db
def test_pages_require_login(client):
    for name in ("insights", "budgets", "assistant"):
        assert client.get(reverse(name)).status_code == 302


@pytest.mark.django_db
def test_missing_key_gives_friendly_error_in_view(login):
    client, _ = login()
    resp = client.post(reverse("assistant"), {"question": "hello"})
    assert resp.status_code == 200
    assert "not configured" in resp.content.decode()


@pytest.mark.django_db
def test_view_uses_htmx_partial(login, mocker):
    client, user = login()
    mocker.patch.object(assistant, "_default_client", return_value=FakeClient("Hi there"))
    resp = client.post(reverse("assistant"), {"question": "hello"}, HTTP_HX_REQUEST="true")
    body = resp.content.decode()
    assert "Hi there" in body and "<html" not in body
