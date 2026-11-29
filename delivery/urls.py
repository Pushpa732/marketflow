from django.urls import path

from . import seller_views

app_name = "delivery"

urlpatterns = [
    path(
        "seller/orders/<slug:order_number>/delivery/",
        seller_views.seller_delivery,
        name="seller_delivery",
    ),
    path(
        "seller/orders/<slug:order_number>/delivery/action/",
        seller_views.seller_delivery_action,
        name="seller_delivery_action",
    ),
]