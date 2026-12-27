from django import template

from ..complaints import can_report
from ..models import ProductModeration, ShopWarning
from ..suspension import active_suspensions

register = template.Library()


@register.inclusion_tag("panel/_seller_alert.html", takes_context=True)
def moderation_alert(context):
    """A red box for sellers who have products switched off by the administrator (all their businesses)."""
    request = context.get("request")
    user = getattr(request, "user", None)
    count = 0
    if user is not None and user.is_authenticated and getattr(user, "is_seller", False):
        count = ProductModeration.objects.filter(product__shop__owner=user).count()
    return {"count": count}


@register.inclusion_tag("panel/_product_notice.html")
def moderation_notice(product):
    """The reason, on the edit page of a product that was switched off."""
    row = None
    if product is not None and getattr(product, "pk", None):
        row = ProductModeration.objects.filter(product_id=product.pk).first()
    return {"row": row}


@register.inclusion_tag("panel/_seller_shop_notices.html", takes_context=True)
def shop_notices(context):
    """Unacknowledged warnings and active suspensions of all the seller's businesses."""
    request = context.get("request")
    user = getattr(request, "user", None)
    warnings, suspensions = [], []
    if user is not None and user.is_authenticated and getattr(user, "is_seller", False):
        warnings = ShopWarning.objects.filter(shop__owner=user, acknowledged_at__isnull=True).select_related("shop")
        suspensions = active_suspensions().filter(shop__owner=user).select_related("shop")
    return {"warnings": warnings, "suspensions": suspensions, "csrf_token": context.get("csrf_token")}


@register.simple_tag(takes_context=True)
def may_report(context, shop):
    return can_report(context["request"].user, shop)


@register.simple_tag
def shop_is_public(shop):
    return shop.is_published and not active_suspensions().filter(shop=shop).exists()