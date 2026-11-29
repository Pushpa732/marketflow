from django import forms

from .models import Delivery


class DeliveryForm(forms.ModelForm):
    class Meta:
        model = Delivery
        fields = ("courier", "tracking_number", "note")
        labels = {
            "courier": "Courier or delivery person",
            "tracking_number": "Tracking number (optional)",
            "note": "Note for the customer (optional)",
        }

    def __init__(self, *args, courier_required=False, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
        self.fields["courier"].required = courier_required
        self.fields["courier"].widget.attrs["list"] = "courier-options"