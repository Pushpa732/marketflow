"""Balances and payments. Statements themselves are never changed here."""
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from panel.audit import record
from panel.moderation import ModerationError

from .models import ZERO, CommissionPayment, Statement


def with_paid(statements):
    """Add .paid (payments that are not voided) to every statement."""
    return statements.annotate(paid=Sum("payments__amount", filter=Q(payments__voided_at__isnull=True)))


def money(value):
    return (value or ZERO).quantize(ZERO)


def describe(statement):
    """Set .paid, .balance, and .status on a statement that came from with_paid()."""
    statement.paid = money(statement.paid)
    statement.balance = money(statement.commission_due - statement.paid)
    if statement.commission_due == 0:
        statement.status = "No charge"
    elif statement.balance == 0:
        statement.status = "Paid"
    else:
        statement.status = "Partly paid" if statement.paid else "Unpaid"
    return statement


def totals(statements):
    """due, paid, and balance over any set of statements."""
    due = money(statements.aggregate(n=Sum("commission_due"))["n"])
    paid = money(
        CommissionPayment.objects.filter(statement__in=statements, voided_at__isnull=True)
        .aggregate(n=Sum("amount"))["n"]
    )
    return {"due": due, "paid": paid, "balance": due - paid}


def unpaid_commission():
    return totals(Statement.objects.all())["balance"]


@transaction.atomic
def record_payment(admin, statement, amount, paid_on, method, reference=""):
    # Lock the statement so two payments cannot both use the same balance.
    Statement.objects.select_for_update().get(pk=statement.pk)
    statement = describe(with_paid(Statement.objects.filter(pk=statement.pk)).get())
    reference = (reference or "").strip()
    if amount is None or amount <= 0:
        raise ModerationError("Enter an amount above zero.")
    if amount > statement.balance:
        raise ModerationError(f"The amount is more than the balance (৳ {statement.balance}).")
    if paid_on > timezone.localdate():
        raise ModerationError("The payment date cannot be in the future.")
    if method != CommissionPayment.Method.CASH and not reference:
        raise ModerationError("Enter the reference or transaction ID.")
    row = CommissionPayment.objects.create(
        statement=statement, amount=amount, paid_on=paid_on, method=method,
        reference=reference, recorded_by_name=admin.username,
    )
    record(admin, "commission.payment", statement, f"৳ {row.amount} by {row.get_method_display()}. {reference}")
    return row


@transaction.atomic
def void_payment(admin, payment, reason):
    payment = CommissionPayment.objects.select_for_update().get(pk=payment.pk)
    reason = (reason or "").strip()[:200]
    if payment.voided_at:
        raise ModerationError("This payment is already voided.")
    if len(reason) < 5:
        raise ModerationError("Write why this payment is wrong (at least 5 characters).")
    payment.voided_at, payment.voided_by_name, payment.void_reason = timezone.now(), admin.username, reason
    payment.save(update_fields=["voided_at", "voided_by_name", "void_reason"])
    record(admin, "commission.payment_void", payment.statement, f"৳ {payment.amount} voided: {reason}")