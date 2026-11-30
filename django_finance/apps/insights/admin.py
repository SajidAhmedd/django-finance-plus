from django.contrib import admin

from django_finance.apps.insights.models import AssistantMessage, Budget, BudgetAlert


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ("user", "category", "monthly_limit", "alert_threshold", "email_alerts")
    list_filter = ("category",)


@admin.register(BudgetAlert)
class BudgetAlertAdmin(admin.ModelAdmin):
    list_display = ("budget", "month", "level", "spent", "read")


@admin.register(AssistantMessage)
class AssistantMessageAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "created_at", "input_tokens", "output_tokens")
