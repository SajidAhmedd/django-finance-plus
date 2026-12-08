from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import TemplateView

from django_finance.apps.insights import assistant, services
from django_finance.apps.insights.engines import anomalies, forecast, subscriptions
from django_finance.apps.insights.forms import AskForm, BudgetForm, ManualTransactionForm
from django_finance.apps.insights.models import AssistantMessage, Budget, BudgetAlert


class InsightsView(LoginRequiredMixin, TemplateView):
    """Single page showing subscriptions (F2), unusual transactions (F3) and the forecast (F4)."""

    template_name = "insights/insights.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        today = date.today()
        txns = services.user_transactions(self.request.user, since=today - timedelta(days=365))
        subs = subscriptions.detect_subscriptions(txns)
        ctx.update(
            subscriptions=subs,
            subscriptions_total=subscriptions.total_monthly_cost(subs),
            anomalies=anomalies.detect_anomalies([t for t in txns if t.date >= today - timedelta(days=90)])[:15],
            # Train on complete months only; predict next calendar month (2 steps ahead)
            forecast=forecast.forecast_next_month(txns, until=today.replace(day=1), horizon=2),
        )
        return ctx


class BudgetListView(LoginRequiredMixin, View):
    template_name = "insights/budgets.html"

    def get(self, request):
        return self._render(request, BudgetForm(user=request.user))

    def post(self, request):
        form = BudgetForm(request.POST, user=request.user)
        if form.is_valid():
            budget = form.save(commit=False)
            budget.user = request.user
            budget.save()
            services.check_budgets(request.user)
            messages.success(request, "Budget saved.")
            return redirect("budgets")
        return self._render(request, form)

    def _render(self, request, form, txn_form=None):
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "statuses": services.budget_statuses(request.user),
                "alerts": BudgetAlert.objects.filter(budget__user=request.user)[:10],
                "txn_form": txn_form or ManualTransactionForm(),
            },
        )


class ManualTransactionView(LoginRequiredMixin, View):
    """POST-only: record a hand-entered transaction, then return to the budgets page."""

    def post(self, request):
        form = ManualTransactionForm(request.POST)
        if form.is_valid():
            d = form.cleaned_data
            services.add_manual_transaction(
                request.user,
                kind=d["kind"],
                merchant=d["merchant"],
                amount=d["amount"],
                category=d["category"],
                on=d["date"],
            )
            messages.success(request, "Transaction added.")
            return redirect("budgets")
        return BudgetListView()._render(request, BudgetForm(user=request.user), txn_form=form)


class BudgetDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        budget = get_object_or_404(Budget, pk=pk, user=request.user)  # ownership check
        budget.delete()
        messages.success(request, "Budget deleted.")
        return redirect("budgets")


class AssistantView(LoginRequiredMixin, View):
    template_name = "insights/assistant.html"
    success_url = reverse_lazy("assistant")

    def get(self, request):
        return render(request, self.template_name, self._ctx(request, AskForm()))

    def post(self, request):
        form = AskForm(request.POST)
        error = None
        if form.is_valid():
            try:
                assistant.ask(request.user, form.cleaned_data["question"])
                form = AskForm()
            except (assistant.AssistantUnavailable, assistant.DailyLimitReached, ValueError) as exc:
                error = str(exc)
        template = "insights/_chat.html" if request.htmx else self.template_name
        return render(request, template, self._ctx(request, form, error))

    def _ctx(self, request, form, error=None):
        return {
            "form": form,
            "error": error,
            "chat": AssistantMessage.objects.filter(user=request.user).order_by("-created_at")[:20][::-1],
            "remaining": max(0, assistant.settings.ASSISTANT_DAILY_LIMIT - assistant.messages_today(request.user)),
        }
