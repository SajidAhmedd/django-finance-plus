from celery import shared_task
from django.contrib.auth import get_user_model

from django_finance.apps.insights.services import check_budgets


@shared_task
def check_budgets_for_user(user_id: int) -> int:
    user = get_user_model().objects.filter(pk=user_id).first()
    return len(check_budgets(user)) if user else 0
