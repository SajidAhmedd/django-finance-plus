from datetime import date

from django import forms

from django_finance.apps.insights.models import CATEGORY_CHOICES, Budget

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


class ManualTransactionForm(forms.Form):
    """Lets a user record spending or income by hand (no bank link needed)."""

    KIND_CHOICES = [("spend", "Spending"), ("income", "Income")]

    kind = forms.ChoiceField(choices=KIND_CHOICES, widget=forms.Select(attrs={"class": INPUT}))
    merchant = forms.CharField(
        max_length=100, widget=forms.TextInput(attrs={"class": INPUT, "placeholder": "e.g. Tesco"})
    )
    amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=0.01,
        widget=forms.NumberInput(attrs={"class": INPUT, "step": "0.01", "min": "0.01"}),
    )
    category = forms.ChoiceField(
        choices=CATEGORY_CHOICES + [("INCOME", "Income")], widget=forms.Select(attrs={"class": INPUT})
    )
    date = forms.DateField(initial=date.today, widget=forms.DateInput(attrs={"class": INPUT, "type": "date"}))

    def clean_date(self):
        d = self.cleaned_data["date"]
        if d > date.today():
            raise forms.ValidationError("The date cannot be in the future.")
        return d
