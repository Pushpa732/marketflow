from django import forms

from .models import COMMENT_MAX_LENGTH

RATING_CHOICES = [
    ("5", "5 - Excellent"),
    ("4", "4 - Good"),
    ("3", "3 - Average"),
    ("2", "2 - Poor"),
    ("1", "1 - Very poor"),
]


class ReviewForm(forms.Form):
    rating = forms.ChoiceField(
        choices=RATING_CHOICES,
        widget=forms.RadioSelect(attrs={"class": "form-check-input"}),
        label="Your rating",
    )
    comment = forms.CharField(
        required=False,
        max_length=COMMENT_MAX_LENGTH,
        widget=forms.Textarea(attrs={"rows": 4, "class": "form-control"}),
        label="Your review (optional)",
    )