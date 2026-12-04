import csv
from datetime import date, timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from accounts.decorators import seller_required
from shops.models import Shop

from .forms import RangeForm
from .services import (
    MAX_DAYS,
    best_sellers,
    build_report,
    customer_rows,
    low_stock_products,
)

ALLOWED_DAYS = (7, 30, 90, 365)
CUSTOMERS_PER_PAGE = 20
NO_SHOP_MESSAGE = "Please create your shop to see reports."


def _seller_shop(user):
    return Shop.objects.filter(owner=user).first()


def _months_back_start(today, months):
    year, month = today.year, today.month - months
    while month <= 0:
        month += 12
        year -= 1
    return date(year, month, 1)


def _daily_range(request, today):
    """Read the chosen dates. Wrong or too long ranges fall back to the last 30 days."""
    form = RangeForm(request.GET)
    start, end = today - timedelta(days=29), today
    if form.is_valid():
        chosen_start, chosen_end = form.cleaned_data["start"], form.cleaned_data["end"]
        if chosen_start or chosen_end:
            candidate_end = chosen_end or today
            candidate_start = chosen_start or candidate_end - timedelta(days=29)
            if candidate_start > candidate_end:
                form.add_error(None, "The start date must not be after the end date.")
            elif (candidate_end - candidate_start).days >= MAX_DAYS:
                form.add_error(None, f"Please choose a period of at most {MAX_DAYS} days.")
            else:
                start, end = candidate_start, candidate_end
    return form, start, end


def _csv_response(report, view):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    filename = f"sales_{view}_{report['start']}_{report['end']}.csv"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("\ufeff")  # lets Excel read the file correctly

    writer = csv.writer(response)
    writer.writerow(
        ["Period", "Orders placed", "Orders accepted", "Orders completed", "Rejected or cancelled",
         "Units sold", "Sales (BDT)", "Items (BDT)", "Delivery charges (BDT)", "Paid (BDT)",
         "Not yet paid (BDT)", "Average order (BDT)"]
    )

    def line(label, data):
        writer.writerow(
            [label, data["placed"], data["accepted"], data["completed"], data["lost"], data["units"],
             data["sales"], data["items_revenue"], data["delivery"], data["paid"], data["unpaid"],
             data["average"]]
        )

    label_format = "%Y-%m" if report["period"] == "month" else "%Y-%m-%d"
    for row in report["rows"]:
        line(row["period"].strftime(label_format), row)
    line("Total", report["totals"])
    return response


@seller_required
def sales_report(request):
    shop = _seller_shop(request.user)
    if shop is None:
        messages.error(request, NO_SHOP_MESSAGE)
        return redirect("shops:shop_profile")

    today = timezone.localdate()
    view = "monthly" if request.GET.get("view") == "monthly" else "daily"
    form = None
    if view == "monthly":
        start, end, period = _months_back_start(today, 11), today, "month"
    else:
        form, start, end = _daily_range(request, today)
        period = "day"

    report = build_report(shop, start, end, period)
    if request.GET.get("export") == "csv":
        return _csv_response(report, view)

    export_params = {"view": view, "start": start.isoformat(), "end": end.isoformat(), "export": "csv"}
    context = {
        "active_tab": "sales",
        "view": view,
        "form": form,
        "report": report,
        "today_totals": build_report(shop, today, today)["totals"],
        "month_totals": build_report(shop, today.replace(day=1), today, "month")["totals"],
        "export_url": f"{request.path}?{urlencode(export_params)}",
    }
    return render(request, "reports/sales_report.html", context)


@seller_required
def products_report(request):
    shop = _seller_shop(request.user)
    if shop is None:
        messages.error(request, NO_SHOP_MESSAGE)
        return redirect("shops:shop_profile")

    try:
        days = int(request.GET.get("days", 30))
    except ValueError:
        days = 30
    if days not in ALLOWED_DAYS:
        days = 30

    context = {
        "active_tab": "products",
        "days": days,
        "day_choices": ALLOWED_DAYS,
        "best": best_sellers(shop, days),
        "low": low_stock_products(shop, days),
    }
    return render(request, "reports/products_report.html", context)


@seller_required
def customers_report(request):
    shop = _seller_shop(request.user)
    if shop is None:
        messages.error(request, NO_SHOP_MESSAGE)
        return redirect("shops:shop_profile")

    query = request.GET.get("q", "").strip()[:100]
    rows = customer_rows(shop, query)
    params = request.GET.copy()
    params.pop("page", None)
    encoded = params.urlencode()

    context = {
        "active_tab": "customers",
        "query": query,
        "total": len(rows),
        "page_obj": Paginator(rows, CUSTOMERS_PER_PAGE).get_page(request.GET.get("page")),
        "query_string": encoded + "&" if encoded else "",
    }
    return render(request, "reports/customers_report.html", context)