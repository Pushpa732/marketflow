"""Builds monthly commission statements.

It only READS orders, payments, and deliveries. Running it again is safe: a
statement that exists is never recalculated, and an order can be on one sale
line and one refund line at most.

A sale counts in the month in which the order became both completed and paid.
"""
from collections import namedtuple
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from orders.models import Order
from payments.models import Payment

from .models import ZERO, CommissionRate, Statement, StatementLine

Event = namedtuple("Event", "kind order_id day amount rate")
Result = namedtuple("Result", "created problems")


def commission_on(amount, percent):
    """Rounded to paisa for each order, so the lines always add up to the total."""
    return (amount * percent / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def first_of_month(day):
    return day.replace(day=1)


def next_month(month):
    return date(month.year + month.month // 12, month.month % 12 + 1, 1)


def rate_for(seller, month):
    """The seller's own rate for this month, else the default rate, else None."""
    for owner in (seller, None):
        row = CommissionRate.objects.filter(seller=owner, effective_from__lte=month).first()
        if row is not None:
            return row.percent
    return None


def _new_sales(seller):
    orders = (
        Order.objects.filter(
            shop__owner=seller,
            status=Order.Status.COMPLETED,
            payment__status=Payment.Status.PAID,
            payment__paid_at__isnull=False,
        )
        .exclude(commission_lines__kind=StatementLine.Kind.SALE)
        .select_related("payment", "delivery")
    )
    for order in orders:
        delivery = getattr(order, "delivery", None)
        completed_at = (delivery and delivery.delivered_at) or order.updated_at
        day = timezone.localdate(max(completed_at, order.payment.paid_at))
        yield Event(StatementLine.Kind.SALE, order.pk, day, order.subtotal, None)


def _new_refunds(seller):
    """Orders that were charged on an earlier statement and refunded since."""
    lines = (
        StatementLine.objects.filter(
            statement__seller=seller,
            kind=StatementLine.Kind.SALE,
            order__payment__status=Payment.Status.REFUNDED,
        )
        .exclude(order__commission_lines__kind=StatementLine.Kind.REFUND)
        .select_related("order__payment")
    )
    for line in lines:
        day = timezone.localdate(line.order.payment.updated_at)
        yield Event(StatementLine.Kind.REFUND, line.order_id, day, line.amount, line.rate)


@transaction.atomic
def _generate_for(seller, this_month):
    """All missing statements of one seller, oldest first. Returns (created, problem)."""
    get_user_model().objects.select_for_update().get(pk=seller.pk)  # one run at a time per seller

    events = list(_new_sales(seller)) + list(_new_refunds(seller))
    if not events:
        return [], None

    last = Statement.objects.filter(seller=seller).order_by("-month").first()
    month = first_of_month(min(event.day for event in events))
    if last:
        month = max(month, next_month(last.month))  # late data goes to the next open month

    credit = last.credit_carried if last else ZERO
    created = []
    while month < this_month and events:
        end = next_month(month)
        due_now = [event for event in events if event.day < end]
        if due_now:
            rate = rate_for(seller, month)
            if rate is None:
                return created, f"{seller.username}: no commission rate for {month:%B %Y}."
            statement = _build(seller, month, rate, due_now, credit)
            credit = statement.credit_carried
            created.append(statement)
            events = [event for event in events if event.day >= end]
        month = end
    return created, None


def _build(seller, month, rate, events, credit):
    statement = Statement(seller=seller, month=month, rate=rate, credit_brought=credit)
    lines = []
    for event in events:
        line_rate = rate if event.rate is None else event.rate  # a refund gives back what was charged
        line = StatementLine(
            order_id=event.order_id, kind=event.kind, occurred_on=event.day, amount=event.amount,
            rate=line_rate, commission=commission_on(event.amount, line_rate),
        )
        lines.append(line)
        if event.kind == StatementLine.Kind.SALE:
            statement.sales_total += line.amount
            statement.sales_commission += line.commission
        else:
            statement.refund_total += line.amount
            statement.refund_commission += line.commission

    net = statement.sales_commission - statement.refund_commission - credit
    statement.commission_due = max(net, ZERO)
    statement.credit_carried = max(-net, ZERO)
    statement.save()
    for line in lines:
        line.statement = statement
    StatementLine.objects.bulk_create(lines)
    return statement


def generate_statements(today=None):
    """Create every missing statement for months that have ended."""
    this_month = first_of_month(today or timezone.localdate())
    created, problems = [], []
    sellers = get_user_model().objects.filter(shops__orders__isnull=False).distinct().order_by("pk")
    for seller in sellers:
        new, problem = _generate_for(seller, this_month)
        created += new
        if problem:
            problems.append(problem)
    return Result(created, problems)