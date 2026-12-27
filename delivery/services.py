from django.db import transaction
from django.db.models import F

from catalog.models import Product
from orders.models import Order

from .models import Delivery

# The delivery details can be changed only while the order is active.
EDITABLE_ORDER_STATUSES = (
    Order.Status.CONFIRMED,
    Order.Status.PROCESSING,
    Order.Status.SHIPPED,
)

ACTIONS = {
    "failed": {
        "label": "Mark delivery as failed",
        "style": "outline-danger",
        "required": Delivery.Status.IN_TRANSIT,
        "status": Delivery.Status.FAILED,
        "error": "Only a delivery that is on the way can be marked as failed.",
    },
    "retry": {
        "label": "Retry delivery",
        "style": "outline-primary",
        "required": Delivery.Status.FAILED,
        "status": Delivery.Status.IN_TRANSIT,
        "error": "Only a failed delivery can be retried.",
    },
}


class DeliveryActionError(Exception):
    """Raised when a delivery action is not allowed."""


def check_delivery_action(delivery, order, action):
    """Return an explanation if the action is not allowed, or None if it is allowed."""
    if action not in ACTIONS:
        return "This action is not available."
    if order.status != Order.Status.SHIPPED:
        return "Delivery problems can only be recorded while the order is shipped."
    if delivery.status != ACTIONS[action]["required"]:
        return ACTIONS[action]["error"]
    return None


def available_delivery_actions(delivery, order):
    """The buttons that make sense for the current delivery status."""
    buttons = []
    for action, info in ACTIONS.items():
        if delivery.status == info["required"]:
            error = check_delivery_action(delivery, order, action)
            buttons.append(
                {
                    "action": action,
                    "label": info["label"],
                    "style": info["style"],
                    "enabled": error is None,
                    "hint": error or "",
                }
            )
    return buttons


def apply_delivery_action(order_id, shop, action):
    """Mark a delivery as failed, or retry it. Works only for orders of this shop."""
    if action not in ACTIONS:
        raise DeliveryActionError("This action is not available.")

    with transaction.atomic():
        order = Order.objects.select_for_update().filter(pk=order_id, shop=shop).first()
        if order is None:
            raise DeliveryActionError("Order not found.")

        delivery = Delivery.objects.select_for_update().filter(order=order).first()
        if delivery is None:
            raise DeliveryActionError("This order has no delivery details yet.")

        error = check_delivery_action(delivery, order, action)
        if error:
            raise DeliveryActionError(error)

        delivery.status = ACTIONS[action]["status"]
        delivery.save(update_fields=["status", "updated_at"])

    return delivery

def can_return(delivery, order):
    """A failed delivery whose goods came back can close the order."""
    return order.status == Order.Status.SHIPPED and delivery.status == Delivery.Status.FAILED


def return_order(order_id, shop):
    """Cancel an order after a failed delivery and put the goods back in stock."""
    with transaction.atomic():
        order = Order.objects.select_for_update().filter(pk=order_id, shop=shop).first()
        if order is None:
            raise DeliveryActionError("Order not found.")
        delivery = Delivery.objects.select_for_update().filter(order=order).first()
        if delivery is None or not can_return(delivery, order):
            raise DeliveryActionError("Only a shipped order with a failed delivery can be returned.")

        for item in order.items.filter(product__shop=shop):
            Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)
        order.status = Order.Status.CANCELLED
        order.save(update_fields=["status", "updated_at"])
    return order