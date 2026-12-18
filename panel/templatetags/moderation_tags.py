from django import template

from ..models import ProductModeration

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