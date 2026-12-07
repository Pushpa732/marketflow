from django.shortcuts import render

from accounts.decorators import seller_required

from .charts import dashboard_charts
from .dashboard import dashboard_data
from .helpers import current_shop


@seller_required
def seller_dashboard(request):
    shop = current_shop(request)
    context = {
        "shop": shop,
        "stats": dashboard_data(shop) if shop else None,
        "charts": dashboard_charts(shop) if shop else None,
    }
    return render(request, "shops/seller_dashboard.html", context)