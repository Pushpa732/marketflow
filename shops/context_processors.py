from .models import Shop


def seller_nav(request):
    """The seller's business name and pending-order count, for the sidebar."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not getattr(user, "is_seller", False):
        return {}
    shop = Shop.objects.filter(owner=user).first()
    return {
        "nav_shop": shop,
        "nav_pending": shop.pending_order_count if shop else 0,
    }