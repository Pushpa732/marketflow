import logging

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from accounts.decorators import customer_required
from orders.models import Order

from . import sslcommerz
from .forms import TransactionIdForm
from .models import Payment
from .services import record_gateway_payment

logger = logging.getLogger(__name__)

DUPLICATE_MESSAGE = (
    "This transaction ID has already been used for another order. Please check it and try again."
)


@customer_required
@require_POST
def submit_transaction_id(request, order_number):
    # Only the customer's own orders can be found here.
    order = get_object_or_404(Order, order_number=order_number, customer=request.user)
    payment = get_object_or_404(Payment, order=order)
    back = redirect("orders:order_detail", order_number=order.order_number)

    if payment.method == Payment.Method.SSLCOMMERZ:
        messages.error(request, "Online payments do not need a transaction ID.")
        return back

    if payment.method == Payment.Method.COD:
        messages.error(request, "Cash on delivery orders do not need a transaction ID.")
        return back

    order_is_closed = order.status in (Order.Status.REJECTED, Order.Status.CANCELLED)
    if payment.status != Payment.Status.PENDING or order_is_closed:
        messages.error(request, "The transaction ID can no longer be changed for this order.")
        return back

    form = TransactionIdForm(request.POST)
    if not form.is_valid():
        messages.error(request, form.errors["transaction_id"][0])
        return back

    transaction_id = form.cleaned_data["transaction_id"]

    already_used = (
        Payment.objects.filter(method=payment.method, transaction_id=transaction_id)
        .exclude(pk=payment.pk)
        .exists()
    )
    if already_used:
        messages.error(request, DUPLICATE_MESSAGE)
        return back

    try:
        with transaction.atomic():
            payment.transaction_id = transaction_id
            payment.save(update_fields=["transaction_id", "updated_at"])
    except IntegrityError:
        messages.error(request, DUPLICATE_MESSAGE)
        return back

    messages.success(
        request,
        f"Transaction ID saved. {order.shop.name} will check it and confirm your payment.",
    )
    return back

def gateway_redirect(request, payment):
    """Send the customer to the SSLCommerz page, or back to the order with an error."""
    urls = {
        kind: request.build_absolute_uri(reverse("payments:gateway_callback", args=[kind]))
        for kind in ("success", "fail", "cancel", "ipn")
    }
    try:
        return redirect(sslcommerz.create_session(payment, urls))
    except sslcommerz.GatewayError as error:
        messages.error(request, str(error))
        return redirect("orders:order_detail", order_number=payment.order.order_number)


@customer_required
@require_POST
def start_online_payment(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, customer=request.user)
    payment = get_object_or_404(Payment, order=order, method=Payment.Method.SSLCOMMERZ)

    closed = order.status in (Order.Status.REJECTED, Order.Status.CANCELLED)
    if closed or payment.status not in (Payment.Status.PENDING, Payment.Status.FAILED):
        messages.error(request, "This order cannot be paid online now.")
        return redirect("orders:order_detail", order_number=order.order_number)

    return gateway_redirect(request, payment)


# SSLCommerz posts here from its own site, so there is no CSRF token and the login cookie
# is not sent. Nothing is changed unless SSLCommerz itself confirms the payment.
@csrf_exempt
@require_POST
def gateway_callback(request, kind):
    tran_id = request.POST.get("tran_id", "")[:30]
    pk = sslcommerz.payment_pk_from(tran_id)
    payment = (
        Payment.objects.select_related("order")
        .filter(pk=pk, method=Payment.Method.SSLCOMMERZ)
        .first()
        if pk
        else None
    )
    if payment is None:
        return HttpResponseBadRequest("Unknown payment.")

    paid = False
    val_id = request.POST.get("val_id", "")[:100]
    if kind in ("success", "ipn") and val_id:
        try:
            if sslcommerz.is_valid_payment(val_id, tran_id, payment.amount):
                record_gateway_payment(payment.pk, tran_id)
                paid = True
        except sslcommerz.GatewayError:
            logger.warning("Could not validate SSLCommerz payment %s", tran_id)

    if kind == "ipn":
        return HttpResponse("OK" if paid else "Not validated", status=200 if paid else 400)

    if paid:
        messages.success(request, "Payment received. Thank you!")
    elif kind == "cancel":
        messages.info(request, "You cancelled the payment. You can pay again from this page.")
    else:
        messages.error(request, "The payment was not completed. You can try again from this page.")
    return redirect("orders:order_detail", order_number=payment.order.order_number)