from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import seller_required
from orders.models import Order
from shops.helpers import current_shop

from .forms import DeliveryForm
from .models import Delivery
from .services import (
    EDITABLE_ORDER_STATUSES,
    DeliveryActionError,
    apply_delivery_action,
    available_delivery_actions,
    can_return,
    return_order,
)

SUCCESS_MESSAGES = {
    "failed": "Delivery marked as failed.",
    "retry": "Delivery is on the way again.",
    "return": "The order was cancelled and the items are back in stock. "
              "If the customer already paid, refund them and mark the payment as refunded.",
}


@seller_required
def seller_delivery(request, order_number):
    shop = current_shop(request)
    if shop is None:
        messages.error(request, "Please create your shop before managing orders.")
        return redirect("shops:shop_profile")

    # Only the orders of this seller's own shop can be found here.
    order = get_object_or_404(Order, order_number=order_number, shop=shop)
    editable = order.status in EDITABLE_ORDER_STATUSES
    delivery = Delivery.objects.filter(order=order).first()
    courier_required = order.status == Order.Status.SHIPPED
    back = redirect("orders:seller_order_detail", order_number=order.order_number)

    if request.method == "POST":
        if not editable:
            messages.error(
                request,
                "Delivery details can only be changed for confirmed, processing, or shipped orders.",
            )
            return back
        form = DeliveryForm(
            request.POST,
            instance=delivery or Delivery(order=order),
            courier_required=courier_required,
        )
        if form.is_valid():
            form.save()
            messages.success(request, "Delivery details saved.")
            return back
    else:
        form = DeliveryForm(instance=delivery, courier_required=courier_required)

    context = {
        "order": order,
        "delivery": delivery,
        "form": form,
        "editable": editable,
        "actions": available_delivery_actions(delivery, order) if delivery else [],
        "can_return": bool(delivery) and can_return(delivery, order),
    }
    return render(request, "delivery/seller_delivery_form.html", context)


@seller_required
@require_POST
def seller_delivery_action(request, order_number):
    shop = current_shop(request)
    if shop is None:
        messages.error(request, "Please create your shop before managing orders.")
        return redirect("shops:shop_profile")

    order = get_object_or_404(Order, order_number=order_number, shop=shop)
    action = request.POST.get("action", "")

    try:
        if action == "return":
            return_order(order.pk, shop)
        else:
            apply_delivery_action(order.pk, shop, action)
    except DeliveryActionError as error:
        messages.error(request, str(error))
        return redirect("delivery:seller_delivery", order_number=order.order_number)

    messages.success(request, SUCCESS_MESSAGES[action])
    return redirect("orders:seller_order_detail", order_number=order.order_number)