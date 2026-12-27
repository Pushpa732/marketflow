from django import forms

from catalog.models import Product
from orders.models import Order

from .models import MAX_NOTE_LENGTH, Complaint, ProductModeration, Suspension
from .moderation import MIN_OTHER_NOTE

ACTIONS = [
    (ProductModeration.State.DISABLED, "Disable: hidden for now, and can be enabled again"),
    (ProductModeration.State.REMOVED, "Remove: hidden for good and kept as evidence"),
]


class ModerationForm(forms.Form):
    action = forms.ChoiceField(
        choices=ACTIONS,
        widget=forms.RadioSelect,
        error_messages={"required": "Choose whether to disable or remove the product."},
    )
    reason = forms.ChoiceField(
        choices=[("", "Choose a reason")] + ProductModeration.Reason.choices,
        error_messages={"required": "Choose a reason."},
    )
    note = forms.CharField(
        required=False,
        max_length=MAX_NOTE_LENGTH,
        label="Note for the seller (optional)",
        widget=forms.Textarea(attrs={"rows": 3, "maxlength": MAX_NOTE_LENGTH}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reason"].widget.attrs["class"] = "form-select"
        self.fields["note"].widget.attrs["class"] = "form-control"

    def clean_note(self):
        return (self.cleaned_data.get("note") or "").strip()

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("reason") == ProductModeration.Reason.OTHER and len(cleaned.get("note", "")) < MIN_OTHER_NOTE:
            self.add_error("note", f"Please describe the reason (at least {MIN_OTHER_NOTE} characters).")
        return cleaned


def _style(form):
    for field in form.fields.values():
        css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
        field.widget.attrs["class"] = css


class SuspendForm(forms.Form):
    reason = forms.ChoiceField(choices=[("", "Choose a reason")] + Suspension.Reason.choices)
    note = forms.CharField(
        required=False, max_length=MAX_NOTE_LENGTH, widget=forms.Textarea(attrs={"rows": 2}),
        label="Note for the seller",
    )
    ends_on = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"type": "date"}), label="Last day (optional)"
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class ComplaintForm(forms.ModelForm):
    class Meta:
        model = Complaint
        fields = ["reason", "details", "order", "product"]
        labels = {"order": "Order (optional)", "product": "Product (optional)"}
        widgets = {"details": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, customer, shop, **kwargs):
        super().__init__(*args, **kwargs)
        orders = Order.objects.filter(customer=customer, shop=shop)
        # Only this customer's own orders, and only products that were in them.
        self.fields["order"].queryset = orders
        self.fields["product"].queryset = Product.objects.filter(order_items__order__in=orders).distinct()
        self.fields["product"].label_from_instance = lambda product: product.name
        _style(self)

    def clean(self):
        cleaned = super().clean()
        order, product = cleaned.get("order"), cleaned.get("product")
        if order and product and not order.items.filter(product=product).exists():
            self.add_error("product", "This product is not in the chosen order.")
        return cleaned