from django.urls import path

from . import views

app_name = "commission"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("rates/", views.rate_list, name="rates"),
    path("check/", views.check_report, name="check"),
    path("statements/<int:pk>/", views.statement_detail, name="statement"),
    path("payments/<int:pk>/void/", views.payment_void, name="payment_void"),
]