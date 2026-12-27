from decimal import Decimal

from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import CommissionPayment, CommissionRate


class RateForm(forms.Form):
    seller = forms.ModelChoiceField(
        queryset=None, required=False, empty_label="Default rate (all sellers without their own)"
    )
    percent = forms.DecimalField(min_value=0, max_value=100, max_digits=5, decimal_places=2, label="Rate (%)")
    effective_from = forms.DateField(
        label="Applies from (month)", input_formats=["%Y-%m"],
        widget=forms.DateInput(attrs={"type": "month"}, format="%Y-%m"),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["seller"].queryset = get_user_model().objects.filter(role="seller").order_by("username")
        self.initial.setdefault("effective_from", timezone.localdate())
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-select" if isinstance(field.widget, forms.Select) else "form-control"


class PaymentForm(forms.Form):
    amount = forms.DecimalField(min_value=Decimal("0.01"), max_digits=14, decimal_places=2, label="Amount (৳)")
    paid_on = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}), label="Date")
    method = forms.ChoiceField(choices=CommissionPayment.Method.choices)
    reference = forms.CharField(required=False, max_length=60, label="Reference (not needed for cash)")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-select" if isinstance(field.widget, forms.Select) else "form-control"