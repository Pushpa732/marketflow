from datetime import timedelta

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from orders.models import Order
from reports.services import ACCEPTED_STATUSES

CHART_DAYS = 30

STATUS_COLORS = {
    "pending": "#f59e0b",
    "confirmed": "#3b82f6",
    "processing": "#6366f1",
    "shipped": "#06b6d4",
    "completed": "#10b981",
    "rejected": "#ef4444",
    "cancelled": "#94a3b8",
}


def daily_sales(shop_ids, days=CHART_DAYS):
    """Revenue and number of accepted orders for each of the last `days` days (Bangladesh dates).

    Days without sales are filled with zeros, so the chart has no gaps.
    """
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    rows = (
        Order.objects.filter(
            shop_id__in=shop_ids,
            status__in=ACCEPTED_STATUSES,
            created_at__date__gte=start,
        )
        .annotate(day=TruncDate("created_at"))
        .order_by()
        .values("day")
        .annotate(revenue=Sum("total"), orders=Count("id"))
    )
    by_day = {row["day"]: row for row in rows}

    labels, revenue, orders = [], [], []
    for offset in range(days):
        day = start + timedelta(days=offset)
        row = by_day.get(day)
        labels.append(day.strftime("%d %b"))
        revenue.append(float(row["revenue"]) if row else 0.0)
        orders.append(row["orders"] if row else 0)
    return {"labels": labels, "revenue": revenue, "orders": orders}


def status_breakdown(shop_ids):
    """How many orders are in each status. Statuses without orders are left out."""
    counts = {
        row["status"]: row["total"]
        for row in Order.objects.filter(shop_id__in=shop_ids)
        .order_by()
        .values("status")
        .annotate(total=Count("id"))
    }
    labels, values, colors = [], [], []
    for value, label in Order.Status.choices:
        if counts.get(value):
            labels.append(str(label))
            values.append(counts[value])
            colors.append(STATUS_COLORS.get(value, "#94a3b8"))
    return {"labels": labels, "values": values, "colors": colors}


def business_revenue(rows):
    """Revenue of each business, from the rows made by `business_rows`."""
    return {
        "labels": [shop.name for shop in rows],
        "values": [float(shop.revenue) for shop in rows],
    }


def dashboard_charts(shop):
    ids = [shop.pk]
    return {"daily": daily_sales(ids), "statuses": status_breakdown(ids)}


def overview_charts(rows):
    ids = [shop.pk for shop in rows]
    return {
        "daily": daily_sales(ids),
        "statuses": status_breakdown(ids),
        "businesses": business_revenue(rows),
    }