from django.shortcuts import render

from accounts.decorators import seller_required

from .dashboard import dashboard_data
from .models import Shop


@seller_required
def seller_dashboard(request):
    # Only the logged-in seller's own shop is ever looked up.
    shop = Shop.objects.filter(owner=request.user).first()
    stats = dashboard_data(shop) if shop else None
    return render(request, "shops/seller_dashboard.html", {"shop": shop, "stats": stats})