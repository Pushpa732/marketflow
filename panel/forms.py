from django import forms

from .models import MAX_NOTE_LENGTH, ProductModeration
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