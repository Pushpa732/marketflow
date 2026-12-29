from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from orders.models import Order
from payments.models import Payment

from .audit import record
from .permissions import admin_required

CLOSED = (Order.Status.REJECTED, Order.Status.CANCELLED)


def _online():
    return Payment.objects.filter(method=Payment.Method.SSLCOMMERZ).select_related("order", "order__shop")


@admin_required
@require_GET
def online_payments(request):
    paid = _online().filter(status__in=[Payment.Status.PAID, Payment.Status.REFUNDED])
    context = {
        "to_refund": _online().filter(status=Payment.Status.PAID, order__status__in=CLOSED).order_by("paid_at"),
        "page": Paginator(paid.order_by("-paid_at", "-id"), 25).get_page(request.GET.get("page")),
    }
    return render(request, "panel/online_payments.html", context)


@admin_required
@require_POST
def mark_refunded(request, pk):
    """Record a refund that the admin has already made in the SSLCommerz merchant panel."""
    with transaction.atomic():
        payment = get_object_or_404(_online().select_for_update(of=("self",)), pk=pk)
        if payment.status != Payment.Status.PAID or payment.order.status not in CLOSED:
            messages.error(request, "Only a paid, cancelled or rejected order can be refunded here.")
        else:
            payment.status = Payment.Status.REFUNDED
            payment.save(update_fields=["status", "updated_at"])
            record(request.user, "payment.refund", payment, f"Amount: {payment.amount}")
            messages.success(request, "Refund recorded.")
    return redirect("panel:online_payments")