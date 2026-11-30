from django import forms

from django_finance.apps.insights.models import Budget

INPUT = "bg-gray-50 border border-gray-300 text-gray-900 text-sm rounded-lg block w-full p-2.5"


class BudgetForm(forms.ModelForm):
    class Meta:
        model = Budget
        fields = ["category", "monthly_limit", "alert_threshold", "email_alerts"]
        widgets = {
            "category": forms.Select(attrs={"class": INPUT}),
            "monthly_limit": forms.NumberInput(attrs={"class": INPUT, "step": "0.01", "min": "1"}),
            "alert_threshold": forms.NumberInput(attrs={"class": INPUT, "min": "10", "max": "100"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_category(self):
        category = self.cleaned_data["category"]
        qs = Budget.objects.filter(user=self.user, category=category)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("You already have a budget for this category.")
        return category


class AskForm(forms.Form):
    question = forms.CharField(
        max_length=1000,
        widget=forms.TextInput(
            attrs={
                "class": INPUT,
                "placeholder": "e.g. How much did I spend on food this month?",
                "autocomplete": "off",
            }
        ),
    )
