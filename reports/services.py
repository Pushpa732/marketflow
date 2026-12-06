from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Max, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncDate, TruncMonth
from django.utils import timezone

from orders.models import Order, OrderItem
from payments.models import Payment

ZERO = Decimal("0.00")
MAX_DAYS = 366

# An order is a sale only after the seller accepted it.
ACCEPTED_STATUSES = [
    Order.Status.CONFIRMED,
    Order.Status.PROCESSING,
    Order.Status.SHIPPED,
    Order.Status.COMPLETED,
]
LOST_STATUSES = [Order.Status.REJECTED, Order.Status.CANCELLED]

LINE_TOTAL = ExpressionWrapper(
    F("unit_price") * F("quantity"),
    output_field=DecimalField(max_digits=14, decimal_places=2),
)


def _as_date(value):
    return value.date() if isinstance(value, datetime) else value


def _money(value):
    """A money amount with exactly two decimals (the database may return 510 instead of 510.00)."""
    return Decimal(value).quantize(Decimal("0.01")) if value is not None else ZERO


def _average(total, count):
    return (total / count).quantize(Decimal("0.01")) if count else ZERO


def day_periods(start, end):
    return [start + timedelta(days=n) for n in range((end - start).days + 1)]


def month_periods(start, end):
    """The first day of every month from the month of start to the month of end."""
    periods = []
    current = date(start.year, start.month, 1)
    while current <= end:
        periods.append(current)
        if current.month == 12:
            current = date(current.year + 1, 1, 1)
        else:
            current = date(current.year, current.month + 1, 1)
    return periods


# ---------------------------------------------------------------- Day 45: sales

def build_report(shop, start, end, period="day"):
    """Sales of one shop between two dates, grouped by day or by month."""
    trunc = TruncDate if period == "day" else TruncMonth
    periods = day_periods(start, end) if period == "day" else month_periods(start, end)
    accepted = Q(status__in=ACCEPTED_STATUSES)

    orders = Order.objects.filter(
        shop=shop, created_at__date__gte=start, created_at__date__lte=end
    )
    order_rows = {
        _as_date(row["p"]): row
        for row in orders.annotate(p=trunc("created_at"))
        .values("p")
        .annotate(
            placed=Count("id"),
            accepted=Count("id", filter=accepted),
            completed=Count("id", filter=Q(status=Order.Status.COMPLETED)),
            lost=Count("id", filter=Q(status__in=LOST_STATUSES)),
            sales=Sum("total", filter=accepted),
            items_revenue=Sum("subtotal", filter=accepted),
            delivery=Sum("delivery_charge", filter=accepted),
        )
        .order_by()
    }

    units = {
        _as_date(row["p"]): row["units"]
        for row in OrderItem.objects.filter(
            order__shop=shop,
            order__status__in=ACCEPTED_STATUSES,
            order__created_at__date__gte=start,
            order__created_at__date__lte=end,
        )
        .annotate(p=trunc("order__created_at"))
        .values("p")
        .annotate(units=Sum("quantity"))
        .order_by()
    }

    paid = {
        _as_date(row["p"]): row["paid"]
        for row in Payment.objects.filter(
            order__shop=shop,
            order__status__in=ACCEPTED_STATUSES,
            status=Payment.Status.PAID,
            order__created_at__date__gte=start,
            order__created_at__date__lte=end,
        )
        .annotate(p=trunc("order__created_at"))
        .values("p")
        .annotate(paid=Sum("amount"))
        .order_by()
    }

    rows = []
    for p in periods:
        data = order_rows.get(p)
        sales = _money(data["sales"]) if data else ZERO
        accepted_count = data["accepted"] if data else 0
        paid_amount = _money(paid.get(p))
        rows.append(
            {
                "period": p,
                "placed": data["placed"] if data else 0,
                "accepted": accepted_count,
                "completed": data["completed"] if data else 0,
                "lost": data["lost"] if data else 0,
                "units": units.get(p, 0),
                "sales": sales,
                "items_revenue": _money(data["items_revenue"]) if data else ZERO,
                "delivery": _money(data["delivery"]) if data else ZERO,
                "paid": paid_amount,
                "unpaid": sales - paid_amount,
                "average": _average(sales, accepted_count),
            }
        )

    totals = {
        key: sum((row[key] for row in rows), ZERO if key in MONEY_KEYS else 0)
        for key in ["placed", "accepted", "completed", "lost", "units", *MONEY_KEYS]
    }
    totals["average"] = _average(totals["sales"], totals["accepted"])

    best = max((row["sales"] for row in rows), default=ZERO)
    for row in rows:
        row["bar"] = round(row["sales"] * 100 / best) if best else 0

    return {"rows": rows, "totals": totals, "start": start, "end": end, "period": period}


MONEY_KEYS = ["sales", "items_revenue", "delivery", "paid", "unpaid"]


# ------------------------------------------------- Day 46: products and customers

def best_sellers(shop, days=30, limit=10):
    """The best-selling products of the last N days (accepted orders only)."""
    start = timezone.localdate() - timedelta(days=days - 1)
    items = OrderItem.objects.filter(
        order__shop=shop,
        order__status__in=ACCEPTED_STATUSES,
        order__created_at__date__gte=start,
    )

    live = (
        items.filter(product__isnull=False)
        .values("product_id")
        .annotate(
            name=Max("product__name"),
            units=Sum("quantity"),
            revenue=Sum(LINE_TOTAL),
            orders=Count("order", distinct=True),
        )
        .order_by()
    )
    # Products deleted since the sale are grouped by the name saved in the order.
    gone = (
        items.filter(product__isnull=True)
        .values("product_name")
        .annotate(units=Sum("quantity"), revenue=Sum(LINE_TOTAL), orders=Count("order", distinct=True))
        .order_by()
    )

    rows = [
        {"name": r["name"], "units": r["units"], "revenue": _money(r["revenue"]),
         "orders": r["orders"], "deleted": False}
        for r in live
    ] + [
        {"name": r["product_name"], "units": r["units"], "revenue": _money(r["revenue"]),
         "orders": r["orders"], "deleted": True}
        for r in gone
    ]
    rows.sort(key=lambda r: (-r["units"], -r["revenue"], r["name"]))
    rows = rows[:limit]

    top = rows[0]["units"] if rows else 0
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
        row["bar"] = round(row["units"] * 100 / top) if top else 0
    return rows


def low_stock_products(shop, days=30):
    """Products at or below their alert level, with the units sold in the last N days."""
    start = timezone.localdate() - timedelta(days=days - 1)
    sold = Coalesce(
        Sum(
            "order_items__quantity",
            filter=Q(
                order_items__order__status__in=ACCEPTED_STATUSES,
                order_items__order__created_at__date__gte=start,
            ),
        ),
        Value(0),
    )
    return (
        shop.products.filter(stock__lte=F("low_stock_threshold"))
        .annotate(sold_recently=sold)
        .order_by("stock", "name")
    )


def customer_rows(shop, query=""):
    """The customers of a shop with their orders and spending (accepted orders only)."""
    shop_orders = Order.objects.filter(shop=shop)
    if query:
        matching = (
            shop_orders.filter(Q(shipping_name__icontains=query) | Q(shipping_phone__icontains=query))
            .values_list("customer_id", flat=True)
            .distinct()
        )
        shop_orders = shop_orders.filter(customer_id__in=list(matching))

    accepted = Q(status__in=ACCEPTED_STATUSES)
    rows = list(
        shop_orders.values("customer_id")
        .annotate(
            orders_count=Count("id"),
            accepted_count=Count("id", filter=accepted),
            spent=Sum("total", filter=accepted),
            last_order=Max("created_at"),
        )
        .order_by()
    )

    # The name and phone from each customer's most recent order.
    latest = {}
    recent = shop_orders.order_by("customer_id", "-created_at", "-id").values(
        "customer_id", "shipping_name", "shipping_phone"
    )
    for order in recent:
        latest.setdefault(order["customer_id"], order)

    for row in rows:
        info = latest[row["customer_id"]]
        row["name"] = info["shipping_name"]
        row["phone"] = info["shipping_phone"]
        row["spent"] = _money(row["spent"])
        row["returning"] = row["orders_count"] >= 2

    rows.sort(key=lambda r: (-r["spent"], -r["orders_count"], r["name"]))
    return rows