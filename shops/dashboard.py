from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from orders.models import Order
from reports.services import ACCEPTED_STATUSES, best_sellers, low_stock_products

RECENT_ORDERS = 5
TOP_PRODUCTS = 5
LOW_STOCK_SHOWN = 5


def _money(value):
    """A money amount with exactly two decimals."""
    return (value or Decimal("0")).quantize(Decimal("0.01"))


def dashboard_data(shop):
    """All the numbers and lists of the dashboard, for ONE shop."""
    orders = Order.objects.filter(shop=shop)
    accepted = orders.filter(status__in=ACCEPTED_STATUSES)
    month_start = timezone.localdate().replace(day=1)

    return {
        "revenue": _money(accepted.aggregate(total=Sum("total"))["total"]),
        "month_revenue": _money(
            accepted.filter(created_at__date__gte=month_start).aggregate(total=Sum("total"))["total"]
        ),
        "orders_total": orders.count(),
        "pending": orders.filter(status=Order.Status.PENDING).count(),
        "products_total": shop.products.count(),
        "products_published": shop.products.filter(is_published=True).count(),
        "customers_total": orders.order_by().values("customer_id").distinct().count(),
        "recent_orders": list(orders.order_by("-created_at", "-id")[:RECENT_ORDERS]),
        "best_sellers": best_sellers(shop, days=30, limit=TOP_PRODUCTS),
        "low_stock_total": shop.low_stock_count,
        "low_stock": list(low_stock_products(shop)[:LOW_STOCK_SHOWN]),
    }