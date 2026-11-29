from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from accounts.decorators import customer_required

from .models import Order
from .workflow import OrderTransitionError, cancel_pending_order


@customer_required
@require_POST
def cancel_order(request, order_number):
    # Only the customer's own orders can be found here.
    order = get_object_or_404(Order, order_number=order_number, customer=request.user)

    try:
        cancel_pending_order(order.pk, request.user)
    except OrderTransitionError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"Order {order.order_number} has been cancelled.")

    return redirect("orders:order_detail", order_number=order.order_number)