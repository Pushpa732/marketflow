from django.urls import path

from . import seller_views

app_name = "moderation"

urlpatterns = [
    path("", seller_views.notices, name="notices"),
]