from django.urls import path

from . import seller_views, views

app_name = "payments"

urlpatterns = [
    path(
        "my/orders/<slug:order_number>/payment/",
        views.submit_transaction_id,
        name="submit_transaction_id",
    ),
    path(
        "my/orders/<slug:order_number>/pay/",
        views.start_online_payment,
        name="start_online_payment",
    ),
    path("payments/sslcommerz/<slug:kind>/", views.gateway_callback, name="gateway_callback"),
    path(
        "seller/orders/<slug:order_number>/payment/",
        seller_views.seller_payment_action,
        name="seller_payment_action",
    ),
]