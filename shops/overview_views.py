from django.shortcuts import render

from accounts.decorators import seller_required

from .charts import overview_charts
from .dashboard import overview_data


@seller_required
def business_overview(request):
    # Read-only: it only reads the logged-in seller's own businesses.
    data = overview_data(request.user)
    charts = overview_charts(data["businesses"]) if data["businesses"] else None
    return render(request, "shops/overview.html", {"data": data, "charts": charts})