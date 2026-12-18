from django.shortcuts import render

from accounts.decorators import seller_required

from .models import ProductModeration


@seller_required
def notices(request):
    """The products of this seller (in every business) that the administrator switched off, and why."""
    rows = (
        ProductModeration.objects.filter(product__shop__owner=request.user)
        .select_related("product", "product__shop")
        .order_by("-updated_at")
    )
    return render(request, "panel/seller_notices.html", {"rows": rows})