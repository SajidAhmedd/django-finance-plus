"""
Creates a demo user with 12 months of realistic UK transactions, so every feature can be
demonstrated and tested without Plaid credentials.

    python manage.py seed_demo_data --email demo@example.com --password demo12345
"""

import random
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from django_finance.apps.plaid.models import Account, Item, Transaction

SUBS = [
    ("Netflix", "ENTERTAINMENT", "10.99", 3),
    ("Spotify", "ENTERTAINMENT", "11.99", 12),
    ("PureGym", "PERSONAL_CARE", "24.99", 1),
    ("iCloud", "GENERAL_SERVICES", "2.99", 20),
]
DAILY = [
    ("Tesco", "FOOD_AND_DRINK", 8, 45),
    ("Pret A Manger", "FOOD_AND_DRINK", 4, 9),
    ("TfL", "TRANSPORTATION", 3, 9),
    ("Amazon", "GENERAL_MERCHANDISE", 8, 60),
    ("Uber Eats", "FOOD_AND_DRINK", 12, 30),
]


class Command(BaseCommand):
    help = "Seed a demo user with 12 months of transactions"

    def add_arguments(self, parser):
        parser.add_argument("--email", default="demo@example.com")
        parser.add_argument("--password", default="demo12345")
        parser.add_argument("--seed", type=int, default=42)

    def handle(self, *args, **opts):
        rng = random.Random(opts["seed"])
        User = get_user_model()
        user, created = User.objects.get_or_create(email=opts["email"])
        if created:
            user.set_password(opts["password"])
            user.save()
            try:  # allauth requires a verified e-mail to log in
                from allauth.account.models import EmailAddress

                EmailAddress.objects.get_or_create(
                    user=user, email=user.email, defaults={"verified": True, "primary": True}
                )
            except ImportError:  # allauth not installed
                self.stdout.write("allauth not available; skipping e-mail verification")
        item, _ = Item.objects.get_or_create(
            user=user,
            item_id=f"demo-item-{user.pk}",
            defaults={
                "access_token": f"demo-token-{user.pk}",
                "institution_id": "demo",
                "institution_name": "Demo Bank",
                "status": "GOOD",
            },
        )
        account, _ = Account.objects.get_or_create(
            item=item,
            account_id=f"demo-acc-{user.pk}",
            defaults={
                "name": "Current Account",
                "account_type": "depository",
                "current_balance": Decimal("2450.00"),
                "iso_currency_code": "GBP",
            },
        )
        Transaction.objects.filter(account=account).delete()
        today, start = date.today(), date.today() - timedelta(days=365)
        rows, n = [], 0

        def add(d, name, cat, amount):
            nonlocal n
            n += 1
            rows.append(
                Transaction(
                    account=account,
                    transaction_id=f"demo-{user.pk}-{n}",
                    amount=Decimal(str(amount)),
                    iso_currency_code="GBP",
                    location={},
                    name=name,
                    merchant_name=name,
                    pending=False,
                    date=d,
                    primary_personal_finance_category=cat,
                )
            )

        d = start
        while d <= today:
            if d.day == 1:
                add(d, "Landlord Rent", "RENT_AND_UTILITIES", 950)
                add(d, "Salary ACME Ltd", "INCOME", -2600)
            if d.day == 15:
                add(d, "Octopus Energy", "RENT_AND_UTILITIES", round(rng.uniform(60, 95), 2))
            for name, cat, price, day in SUBS:
                if d.day == day:
                    add(d, name, cat, price)
            for name, cat, lo, hi in DAILY:
                if rng.random() < 0.18:
                    # gentle upward trend in food spending over the year
                    trend = 1 + 0.25 * (d - start).days / 365 if cat == "FOOD_AND_DRINK" else 1
                    add(d, name, cat, round(rng.uniform(lo, hi) * trend, 2))
            d += timedelta(days=1)
        # planted anomalies for the demo
        add(today - timedelta(days=6), "Gucci London", "GENERAL_MERCHANDISE", 780)
        add(today - timedelta(days=3), "Pret A Manger", "FOOD_AND_DRINK", 210)
        Transaction.objects.bulk_create(rows)
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(rows)} transactions for {user.email}"))
