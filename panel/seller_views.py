from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import seller_required

from .models import ProductModeration, ShopWarning


@seller_required
def notices(request):
    """The products of this seller (in every business) that the administrator switched off, and why."""
    rows = (
        ProductModeration.objects.filter(product__shop__owner=request.user)
        .select_related("product", "product__shop")
        .order_by("-updated_at")
    )
    return render(request, "panel/seller_notices.html", {"rows": rows})


@seller_required
@require_POST
def acknowledge_warning(request, pk):
    row = get_object_or_404(ShopWarning, pk=pk, shop__owner=request.user)
    if row.acknowledged_at is None:
        row.acknowledged_at = timezone.now()
        row.save(update_fields=["acknowledged_at"])
    return redirect("shops:seller_dashboard")