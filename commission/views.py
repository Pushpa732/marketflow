"""Administrator pages for commission, and the seller's read-only page."""
import csv
from datetime import datetime

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.decorators import seller_required
from delivery.models import Delivery
from orders.models import Order
from panel.moderation import ModerationError
from panel.permissions import admin_required
from payments.models import Payment

from . import rates, services
from .engine import generate_statements
from .forms import PaymentForm, RateForm
from .models import CommissionPayment, CommissionRate, Statement


@admin_required
@require_http_methods(["GET", "POST"])
def rate_list(request):
    form = RateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        rates.set_rate(request.user, **form.cleaned_data)
        messages.success(request, "The rate was saved.")
        return redirect("commission:rates")
    history = CommissionRate.objects.select_related("seller")
    return render(request, "commission/rates.html", {"form": form, "history": history})


def _month(value):
    try:
        return datetime.strptime(value, "%Y-%m").date()
    except ValueError:
        return None


def _safe(text):
    """Stop a spreadsheet from running text such as =HYPERLINK(...) as a formula."""
    text = str(text)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


@admin_required
@require_GET
def overview(request):
    result = generate_statements()  # safe to repeat: only missing months are created
    months = list(Statement.objects.dates("month", "month", order="DESC"))
    month = _month(request.GET.get("month", ""))
    if month is None and months:
        month = months[0]

    found = Statement.objects.filter(month=month) if month else Statement.objects.none()
    rows = [services.describe(s) for s in services.with_paid(found.select_related("seller")).order_by("seller__username")]

    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        name = f"{month:%Y-%m}" if month else "none"
        response["Content-Disposition"] = f'attachment; filename="commission_{name}.csv"'
        response.write("\ufeff")  # so Excel reads UTF-8
        writer = csv.writer(response)
        writer.writerow(["Seller", "Month", "Sales", "Refunds", "Rate %", "Commission", "Paid", "Balance", "Status"])
        for s in rows:
            writer.writerow([
                _safe(s.seller.username), f"{s.month:%Y-%m}", s.sales_total, s.refund_total, s.rate,
                s.commission_due, s.paid, s.balance, s.status,
            ])
        return response

    context = {
        "rows": rows,
        "months": months,
        "month": month,
        "month_totals": services.totals(found),
        "all_totals": services.totals(Statement.objects.all()),
        "problems": result.problems,
    }
    return render(request, "commission/overview.html", context)


def _statement(pk, **extra):
    rows = services.with_paid(Statement.objects.select_related("seller").filter(pk=pk, **extra))
    return services.describe(get_object_or_404(rows))


def _statement_context(statement):
    return {
        "statement": statement,
        "lines": statement.lines.select_related("order", "order__shop"),
        "payments": statement.payments.all(),
    }


@admin_required
@require_http_methods(["GET", "POST"])
def statement_detail(request, pk):
    statement = _statement(pk)
    initial = {"amount": statement.balance, "paid_on": timezone.localdate()}
    form = PaymentForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            services.record_payment(request.user, statement, **form.cleaned_data)
        except ModerationError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, "The payment was recorded.")
            return redirect("commission:statement", pk=pk)
    return render(request, "commission/statement.html", {**_statement_context(statement), "form": form})


@admin_required
@require_POST
def payment_void(request, pk):
    payment = get_object_or_404(CommissionPayment, pk=pk)
    try:
        services.void_payment(request.user, payment, request.POST.get("reason", ""))
    except ModerationError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "The payment was voided.")
    return redirect("commission:statement", pk=payment.statement_id)


@seller_required
@require_GET
def my_commission(request):
    own = Statement.objects.filter(seller=request.user)
    rows = [services.describe(s) for s in services.with_paid(own).order_by("-month")]
    credit = rows[0].credit_carried if rows else 0
    context = {"rows": rows, "totals": services.totals(own), "credit": credit}
    return render(request, "commission/my_commission.html", context)


@seller_required
@require_GET
def my_statement(request, pk):
    statement = _statement(pk, seller=request.user)
    return render(request, "commission/my_statement.html", _statement_context(statement))


@admin_required
@require_GET
def check_report(request):
    """Orders where commission could be avoided. Read only: it changes nothing."""
    orders = Order.objects.select_related("shop", "shop__owner", "payment").order_by("-created_at", "-id")
    context = {
        "sections": [
            ("Completed, but not marked paid", orders.filter(
                status=Order.Status.COMPLETED,
                payment__status__in=[Payment.Status.PENDING, Payment.Status.FAILED],
            )[:200]),
            ("Marked refunded", orders.filter(payment__status=Payment.Status.REFUNDED)[:200]),
            ("Returned after a failed delivery", orders.filter(
                status=Order.Status.CANCELLED, delivery__status=Delivery.Status.FAILED,
            )[:200]),
        ]
    }
    return render(request, "commission/check_report.html", context)