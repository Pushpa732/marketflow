from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.utils import timezone

from catalog.models import Product
from commission.services import unpaid_commission
from orders.models import Order
from reports.services import ACCEPTED_STATUSES
from shops.models import Shop

from .models import Complaint, ProductModeration
from .suspension import active_suspensions

RECENT = 5


def attention_counts():
    """What the administrator should look at."""
    return {
        "complaints": Complaint.objects.filter(status__in=Complaint.UNFINISHED).count(),
        "disabled": ProductModeration.objects.filter(state=ProductModeration.State.DISABLED).count(),
        "suspended": active_suspensions().values("shop_id").distinct().count(),
        "unpaid": unpaid_commission(),
    }


def platform_overview():
    """The numbers of the whole marketplace, for the admin dashboard."""
    User = get_user_model()
    now = timezone.now()
    today = timezone.localdate()

    users = User.objects.aggregate(
        total=Count("id"),
        customers=Count("id", filter=Q(role="customer")),
        sellers=Count("id", filter=Q(role="seller")),
        admins=Count("id", filter=Q(role="admin")),
        new_week=Count("id", filter=Q(date_joined__gte=now - timedelta(days=7))),
    )
    shops = Shop.objects.aggregate(
        total=Count("id"),
        published=Count("id", filter=Q(is_published=True, is_active=True)),
        draft=Count("id", filter=Q(is_published=False, is_active=True)),
        inactive=Count("id", filter=Q(is_active=False)),
    )
    products = Product.objects.aggregate(
        total=Count("id"),
        published=Count("id", filter=Q(is_published=True)),
        draft=Count("id", filter=Q(is_published=False)),
    )
    # The names on the left must not be the same as a field of Order (it has "total"), or Django refuses to add up.
    counted = Order.objects.aggregate(
        n_all=Count("id"),
        n_pending=Count("id", filter=Q(status=Order.Status.PENDING)),
        n_completed=Count("id", filter=Q(status=Order.Status.COMPLETED)),
        n_last_30=Count("id", filter=Q(created_at__date__gte=today - timedelta(days=29))),
        value_30=Sum(
            "total",
            filter=Q(status__in=ACCEPTED_STATUSES, created_at__date__gte=today - timedelta(days=29)),
        ),
    )
    orders = {
        "total": counted["n_all"],
        "pending": counted["n_pending"],
        "completed": counted["n_completed"],
        "last_30": counted["n_last_30"],
        "sales_30": (counted["value_30"] or Decimal("0")).quantize(Decimal("0.01")),
    }

    return {
        "users": users,
        "shops": shops,
        "products": products,
        "orders": orders,
        "recent_users": list(User.objects.order_by("-date_joined", "-id")[:RECENT]),
        "recent_shops": list(Shop.objects.select_related("owner").order_by("-created_at", "-id")[:RECENT]),
        "recent_orders": list(Order.objects.select_related("shop", "customer").order_by("-created_at", "-id")[:RECENT]),
    }