from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from django_finance.apps.common.models import BaseModel

# Plaid "personal finance category" primary values (subset used for budgeting).
CATEGORY_CHOICES = [
    ("FOOD_AND_DRINK", "Food & drink"),
    ("GENERAL_MERCHANDISE", "Shopping"),
    ("TRANSPORTATION", "Transport"),
    ("ENTERTAINMENT", "Entertainment"),
    ("RENT_AND_UTILITIES", "Rent & utilities"),
    ("PERSONAL_CARE", "Personal care"),
    ("GENERAL_SERVICES", "Services & subscriptions"),
    ("TRAVEL", "Travel"),
    ("MEDICAL", "Medical"),
    ("LOAN_PAYMENTS", "Loan payments"),
    ("OTHER", "Other"),
]


class Budget(BaseModel):
    """F1 - A monthly spending limit for one category."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="budgets", on_delete=models.CASCADE)
    category = models.CharField(max_length=64, choices=CATEGORY_CHOICES)
    monthly_limit = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("1.00"))]
    )
    alert_threshold = models.PositiveSmallIntegerField(
        default=80,
        validators=[MinValueValidator(10), MaxValueValidator(100)],
        help_text=_("Send a warning when this percentage of the limit has been spent."),
    )
    email_alerts = models.BooleanField(default=True)

    class Meta:
        ordering = ("category",)
        constraints = [models.UniqueConstraint(fields=["user", "category"], name="unique_budget_per_category")]

    def __str__(self):
        return f"{self.get_category_display()} £{self.monthly_limit}/month ({self.user})"


class BudgetAlert(BaseModel):
    """Records that an alert was sent, so each level is only sent once per month (idempotency)."""

    class Level(models.TextChoices):
        WARNING = "WARNING", _("Warning")
        EXCEEDED = "EXCEEDED", _("Exceeded")

    budget = models.ForeignKey(Budget, related_name="alerts", on_delete=models.CASCADE)
    month = models.CharField(max_length=7, help_text=_("YYYY-MM"))
    level = models.CharField(max_length=10, choices=Level)
    spent = models.DecimalField(max_digits=12, decimal_places=2)
    read = models.BooleanField(default=False)

    class Meta:
        ordering = ("-created_at",)
        constraints = [models.UniqueConstraint(fields=["budget", "month", "level"], name="one_alert_per_level_month")]

    def __str__(self):
        return f"{self.level} {self.budget} {self.month}"


class AssistantMessage(BaseModel):
    """F5 - Chat history with the AI money assistant (kept per user for context and auditing)."""

    class Role(models.TextChoices):
        USER = "user", _("User")
        ASSISTANT = "assistant", _("Assistant")

    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="assistant_messages", on_delete=models.CASCADE)
    role = models.CharField(max_length=10, choices=Role)
    content = models.TextField()
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("created_at",)

    def __str__(self):
        return f"{self.role}: {self.content[:40]}"
