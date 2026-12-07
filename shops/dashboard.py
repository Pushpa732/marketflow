from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, F, Q, Sum
from django.utils import timezone

from catalog.models import Product
from orders.models import Order, OrderItem
from reports.services import ACCEPTED_STATUSES, best_sellers, low_stock_products

from .helpers import owned_shops

RECENT_ORDERS = 5
OVERVIEW_ORDERS = 8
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


def business_rows(user):
    """Every business of ONE seller with its numbers, in three queries."""
    shops = list(owned_shops(user))
    ids = [shop.pk for shop in shops]

    products = {
        row["shop_id"]: row["product_count"]
        for row in Product.objects.filter(shop_id__in=ids)
        .order_by()
        .values("shop_id")
        .annotate(product_count=Count("id"))
    }
    orders = {
        row["shop_id"]: row
        for row in Order.objects.filter(shop_id__in=ids)
        .order_by()
        .values("shop_id")
        .annotate(
            order_count=Count("id"),
            pending_count=Count("id", filter=Q(status=Order.Status.PENDING)),
            revenue_sum=Sum("total", filter=Q(status__in=ACCEPTED_STATUSES)),
        )
    }

    for shop in shops:
        row = orders.get(shop.pk, {})
        shop.product_total = products.get(shop.pk, 0)
        shop.order_total = row.get("order_count", 0)
        shop.pending_total = row.get("pending_count", 0)
        shop.revenue = _money(row.get("revenue_sum"))
    return shops


def overview_data(user):
    """The combined numbers of ALL businesses of ONE seller. Nobody else's data is ever included."""
    rows = business_rows(user)
    ids = [shop.pk for shop in rows]

    orders = Order.objects.filter(shop_id__in=ids)
    accepted = orders.filter(status__in=ACCEPTED_STATUSES)
    products = Product.objects.filter(shop_id__in=ids)
    low_stock = products.filter(stock__lte=F("low_stock_threshold"))
    today = timezone.localdate()

    revenue = _money(sum((shop.revenue for shop in rows), Decimal("0")))
    for shop in rows:
        shop.share = round(shop.revenue * 100 / revenue) if revenue else 0

    best = (
        OrderItem.objects.filter(
            order__shop_id__in=ids,
            order__status__in=ACCEPTED_STATUSES,
            order__created_at__date__gte=today - timedelta(days=30),
        )
        .order_by()
        .values("product_name", "order__shop__name")
        .annotate(units=Sum("quantity"))
        .order_by("-units", "product_name")[:TOP_PRODUCTS]
    )

    return {
        "businesses": rows,
        "business_count": len(rows),
        "revenue": revenue,
        "month_revenue": _money(
            accepted.filter(created_at__date__gte=today.replace(day=1)).aggregate(total=Sum("total"))["total"]
        ),
        "orders_total": sum(shop.order_total for shop in rows),
        "pending": sum(shop.pending_total for shop in rows),
        "products_total": sum(shop.product_total for shop in rows),
        "products_published": products.filter(is_published=True).count(),
        "customers_total": orders.order_by().values("customer_id").distinct().count(),
        "low_stock_total": low_stock.count(),
        "recent_orders": list(orders.select_related("shop").order_by("-created_at", "-id")[:OVERVIEW_ORDERS]),
        "best_sellers": [
            {"name": row["product_name"], "shop": row["order__shop__name"], "units": row["units"]}
            for row in best
        ],
        "low_stock": list(low_stock.select_related("shop").order_by("stock", "name")[:LOW_STOCK_SHOWN]),
    }