from django.urls import path

from . import discover_views, views

app_name = "ai_assistant"

urlpatterns = [
    path("seller/ai/description/", views.draft_description, name="draft_description"),
    path("discover/", discover_views.discover, name="discover"),
]