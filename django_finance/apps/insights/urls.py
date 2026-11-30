from django.urls import path

from django_finance.apps.insights.views import AssistantView, BudgetDeleteView, BudgetListView, InsightsView

urlpatterns = [
    path("", InsightsView.as_view(), name="insights"),
    path("budgets/", BudgetListView.as_view(), name="budgets"),
    path("budgets/<int:pk>/delete/", BudgetDeleteView.as_view(), name="budget_delete"),
    path("assistant/", AssistantView.as_view(), name="assistant"),
]
