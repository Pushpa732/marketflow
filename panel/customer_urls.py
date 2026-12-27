from django.urls import path

from . import customer_views

app_name = "report"

urlpatterns = [
    path("shop/<slug:slug>/", customer_views.report_shop, name="shop"),
]