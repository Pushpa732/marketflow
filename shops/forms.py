from django import forms
from django.core.files.uploadedfile import UploadedFile

from customers.forms import PhoneField
from customers.models import phone_validator

from .models import Shop


class ShopForm(forms.ModelForm):
    bkash_number = PhoneField(
        required=False,
        max_length=20,
        validators=[phone_validator],
        label="bKash number for payments (optional)",
        help_text="Customers who choose bKash are asked to send money to this number.",
    )
    nagad_number = PhoneField(
        required=False,
        max_length=20,
        validators=[phone_validator],
        label="Nagad number for payments (optional)",
        help_text="Customers who choose Nagad are asked to send money to this number.",
    )

    class Meta:
        model = Shop
        fields = (
            "name",
            "logo",
            "description",
            "category",
            "contact_phone",
            "contact_email",
            "delivery_charge",
            "bkash_number",
            "nagad_number",
        )
        labels = {"delivery_charge": "Delivery charge per order (৳)"}
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, owner=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
        self.fields["delivery_charge"].required = False
        self.fields["delivery_charge"].widget.attrs.update({"min": "0", "max": "5000"})

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if self.owner is not None:
            same_name = Shop.objects.filter(owner=self.owner, name__iexact=name)
            if same_name.exclude(pk=self.instance.pk).exists():
                raise forms.ValidationError("You already have a business with this name.")
        return name

    def clean_logo(self):
        logo = self.cleaned_data.get("logo")
        if isinstance(logo, UploadedFile) and logo.size > 2 * 1024 * 1024:
            raise forms.ValidationError("The logo is too large. The maximum size is 2 MB.")
        return logo

    def clean_delivery_charge(self):
        charge = self.cleaned_data.get("delivery_charge")
        if charge is None:
            # Left empty: keep the current charge (or the default for a new shop).
            return self.instance.delivery_charge
        return charge