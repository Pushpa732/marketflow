from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("seller/reports/", views.sales_report, name="sales_report"),
    path("seller/reports/products/", views.products_report, name="products_report"),
    path("seller/reports/customers/", views.customers_report, name="customers_report"),
]