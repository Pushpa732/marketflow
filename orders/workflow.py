from django.db import transaction
from django.db.models import F
from django.utils import timezone

from catalog.models import Product
from delivery.models import Delivery
from payments.models import Payment

from .models import Order


class OrderTransitionError(Exception):
    """Raised when an order action is not allowed or cannot be completed."""


# action name: (status the order must have now, status it gets)
SELLER_ACTIONS = {
    "confirm": (Order.Status.PENDING, Order.Status.CONFIRMED),
    "reject": (Order.Status.PENDING, Order.Status.REJECTED),
    "process": (Order.Status.CONFIRMED, Order.Status.PROCESSING),
    "ship": (Order.Status.PROCESSING, Order.Status.SHIPPED),
    "complete": (Order.Status.SHIPPED, Order.Status.COMPLETED),
}


def _deduct_stock(order):
    """Check the stock of every item and reduce it. Raises an error if anything is short."""
    needed = {}
    for item in order.items.select_related("product"):
        if item.product is None or item.product.shop_id != order.shop_id:
            raise OrderTransitionError(
                f"'{item.product_name}' no longer exists in your shop, so this order "
                "cannot be confirmed. You can reject it."
            )
        needed[item.product_id] = needed.get(item.product_id, 0) + item.quantity

    # Lock the products (in a fixed order) so nobody else changes the stock meanwhile.
    products = {
        product.pk: product
        for product in Product.objects.select_for_update(of=("self",))
        .filter(pk__in=list(needed))
        .order_by("pk")
    }

    shortages = []
    for product_id, quantity in needed.items():
        product = products[product_id]
        if product.stock < quantity:
            shortages.append(
                f"{product.name} (ordered {quantity}, in stock {product.stock})"
            )
    if shortages:
        raise OrderTransitionError(
            "Not enough stock for: " + "; ".join(shortages)
            + ". Update your stock or reject the order."
        )

    for product_id, quantity in needed.items():
        Product.objects.filter(pk=product_id).update(stock=F("stock") - quantity)


def _start_delivery(order):
    """Shipping needs a courier name. The delivery becomes 'On the way'."""
    delivery = Delivery.objects.select_for_update().filter(order=order).first()
    if delivery is None or not delivery.courier:
        raise OrderTransitionError(
            "Enter the courier name in the delivery details before marking the order as shipped."
        )
    delivery.status = Delivery.Status.IN_TRANSIT
    delivery.shipped_at = timezone.now()
    delivery.save(update_fields=["status", "shipped_at", "updated_at"])


def _finish_delivery(order):
    """Completing the order marks the delivery as delivered, unless it failed."""
    delivery, _ = Delivery.objects.select_for_update().get_or_create(order=order)
    if delivery.status == Delivery.Status.FAILED:
        raise OrderTransitionError(
            "The delivery failed. Retry the delivery or contact the customer "
            "before completing the order."
        )
    delivery.status = Delivery.Status.DELIVERED
    delivery.delivered_at = timezone.now()
    delivery.save(update_fields=["status", "delivered_at", "updated_at"])


def apply_seller_action(order_id, shop, action):
    """Carry out a seller action on an order of this shop. Returns the updated order."""
    if action not in SELLER_ACTIONS:
        raise OrderTransitionError("This action is not available.")

    required_status, new_status = SELLER_ACTIONS[action]

    with transaction.atomic():
        # Lock the order row. shop=shop makes sure it belongs to this seller.
        order = Order.objects.select_for_update().filter(pk=order_id, shop=shop).first()
        if order is None:
            raise OrderTransitionError("Order not found.")

        if order.status != required_status:
            raise OrderTransitionError(
                f"This action is not possible because the order is {order.get_status_display().lower()}."
            )

        if action == "confirm":
            unpaid_online = Payment.objects.filter(
                order=order, method=Payment.Method.SSLCOMMERZ
            ).exclude(status=Payment.Status.PAID)
            if unpaid_online.exists():
                raise OrderTransitionError(
                    "The customer has not completed the online payment yet, so this order "
                    "cannot be confirmed."
                )
            _deduct_stock(order)
        elif action == "ship":
            _start_delivery(order)
        elif action == "complete":
            _finish_delivery(order)

        order.status = new_status
        order.save(update_fields=["status", "updated_at"])

    return order



def cancel_pending_order(order_id, customer):
    """Let a customer cancel their own order, but only while it is still pending."""
    with transaction.atomic():
        # Lock the order row. customer=customer makes sure it is the customer's own order.
        order = Order.objects.select_for_update().filter(pk=order_id, customer=customer).first()
        if order is None:
            raise OrderTransitionError("Order not found.")

        if order.status == Order.Status.CANCELLED:
            raise OrderTransitionError("This order is already cancelled.")

        if order.status != Order.Status.PENDING:
            raise OrderTransitionError(
                "This order can no longer be cancelled because it is "
                f"{order.get_status_display().lower()}. Please contact the shop."
            )

        order.status = Order.Status.CANCELLED
        order.save(update_fields=["status", "updated_at"])

    return order