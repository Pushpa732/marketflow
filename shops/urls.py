from django.urls import path

from . import dashboard_views, views

app_name = "shops"

urlpatterns = [
    path("dashboard/", dashboard_views.seller_dashboard, name="seller_dashboard"),
    path("profile/", views.shop_profile, name="shop_profile"),
    path("publish/", views.toggle_publish, name="toggle_publish"),
]