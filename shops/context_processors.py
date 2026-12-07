from django.urls import reverse

from .helpers import MAX_SHOPS_PER_SELLER, current_shop, owned_shops

# Pages that make sense for any business. After switching, the seller stays on these.
# Detail and form pages are left out, because a record of one business is a 404 in another.
SWITCH_STABLE_PAGES = {
    "shops:seller_dashboard",
    "shops:business_list",
    "shops:shop_profile",
    "catalog:product_list",
    "orders:seller_order_list",
    "reports:sales_report",
    "reports:products_report",
    "reports:customers_report",
    "accounts:account_settings",
}


def seller_nav(request):
    """What the seller's top bar and sidebar need: the current business and all own businesses."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not getattr(user, "is_seller", False):
        return {}

    shop = current_shop(request)
    shops = list(owned_shops(user))
    match = request.resolver_match
    stay_here = match is not None and match.view_name in SWITCH_STABLE_PAGES

    return {
        "nav_shop": shop,
        "nav_shops": shops,
        "nav_can_add": len(shops) < MAX_SHOPS_PER_SELLER,
        "nav_switch_next": request.path if stay_here else reverse("shops:seller_dashboard"),
        "nav_pending": shop.pending_order_count if shop else 0,
    }