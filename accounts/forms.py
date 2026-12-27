from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from . import throttle
from .models import User


class RegisterForm(UserCreationForm):
    ROLE_CHOICES = [
        (User.Role.CUSTOMER, "Customer (I want to buy)"),
        (User.Role.SELLER, "Seller (I want to open a shop)"),
    ]
    role = forms.ChoiceField(choices=ROLE_CHOICES, label="I am a")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "phone", "role")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True
        for name, field in self.fields.items():
            css_class = "form-select" if name == "role" else "form-control"
            field.widget.attrs["class"] = css_class

            

class LoginForm(AuthenticationForm):
    def clean(self):
        username = self.cleaned_data.get("username") or ""
        if throttle.is_locked(self.request, username):
            raise forms.ValidationError("Too many wrong passwords. Please try again in 15 minutes.")
        try:
            data = super().clean()
        except forms.ValidationError:
            throttle.add_failure(self.request, username)
            raise
        throttle.clear(self.request, username)
        return data

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"