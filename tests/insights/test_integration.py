"""Integration / system-level tests: seed realistic data and exercise every feature end to end."""

import pytest
from django.core.management import call_command
from django.urls import reverse

from django_finance.apps.insights import services
from django_finance.apps.insights.engines import anomalies, forecast, subscriptions


@pytest.mark.django_db
def test_seed_data_drives_all_features(client):
    call_command("seed_demo_data", email="demo@example.com", password="demo12345")
    from django.contrib.auth import get_user_model

    user = get_user_model().objects.get(email="demo@example.com")
    txns = services.user_transactions(user)
    assert len(txns) > 300

    names = {s.display_name for s in subscriptions.detect_subscriptions(txns)}
    assert {"Netflix", "Spotify", "PureGym", "iCloud"} <= names

    flagged = {a.transaction.merchant for a in anomalies.detect_anomalies(txns)}
    assert "Gucci London" in flagged and "Pret A Manger" in flagged

    assert forecast.forecast_next_month(txns).method == "holt"

    client.force_login(user)
    page = client.get(reverse("insights")).content.decode()
    assert "Netflix" in page and "Gucci London" in page and "Next month forecast" in page


@pytest.mark.django_db
def test_seed_is_repeatable():
    call_command("seed_demo_data", email="d@example.com")
    call_command("seed_demo_data", email="d@example.com")
    from django_finance.apps.plaid.models import Transaction

    first = Transaction.objects.count()
    call_command("seed_demo_data", email="d@example.com")
    assert Transaction.objects.count() == first
