from .models import Shop

SESSION_KEY = "current_shop_id"
MAX_SHOPS_PER_SELLER = 10
_UNSET = object()


def owned_shops(user):
    """Every business of this seller, and nobody else's. Active ones come first."""
    return Shop.objects.filter(owner=user).order_by("-is_active", "name")


def current_shop(request):
    """The business the seller is working on now, or None if the seller has none.

    The session only remembers a number. It is never trusted: the number is checked
    against the seller's own businesses on every request.
    """
    cached = getattr(request, "_current_shop", _UNSET)
    if cached is not _UNSET:
        return cached

    shop = None
    user = request.user
    if user.is_authenticated:
        shops = Shop.objects.filter(owner=user)
        chosen = request.session.get(SESSION_KEY)
        if chosen is not None and str(chosen).isdigit():
            shop = shops.filter(pk=int(chosen)).first()
        if shop is None:
            shop = shops.filter(is_active=True).order_by("id").first() or shops.order_by("id").first()
            if shop is not None:
                request.session[SESSION_KEY] = shop.pk
            else:
                request.session.pop(SESSION_KEY, None)

    request._current_shop = shop
    return shop


def select_shop(request, shop):
    """Remember which business the seller works on. The caller must have checked the owner."""
    request.session[SESSION_KEY] = shop.pk
    request._current_shop = shop