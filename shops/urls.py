from django.urls import path

from . import business_views, dashboard_views, overview_views, views

app_name = "shops"

urlpatterns = [
    path("dashboard/", dashboard_views.seller_dashboard, name="seller_dashboard"),
    path("overview/", overview_views.business_overview, name="overview"),
    path("profile/", views.shop_profile, name="shop_profile"),
    path("publish/", views.toggle_publish, name="toggle_publish"),
    path("businesses/", business_views.business_list, name="business_list"),
    path("businesses/new/", business_views.business_create, name="business_create"),
    path("businesses/<int:pk>/edit/", business_views.business_edit, name="business_edit"),
    path("businesses/<int:pk>/select/", business_views.business_select, name="business_select"),
    path("businesses/<int:pk>/deactivate/", business_views.business_deactivate, name="business_deactivate"),
    path("businesses/<int:pk>/activate/", business_views.business_activate, name="business_activate"),
    path("businesses/<int:pk>/delete/", business_views.business_delete, name="business_delete"),
]