"""Admin pages for shops and the complaint queue."""
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from shops.models import Shop

from . import complaints, suspension
from .forms import SuspendForm
from .models import Complaint
from .moderation import ModerationError
from .permissions import admin_required

PAGE_SIZE = 25


def _page(request, rows):
    keep = request.GET.copy()
    keep.pop("page", None)
    return Paginator(rows, PAGE_SIZE).get_page(request.GET.get("page")), keep.urlencode()


@admin_required
@require_GET
def shop_list(request):
    query = request.GET.get("q", "").strip()[:100]
    only_suspended = request.GET.get("suspended") == "1"
    shops = Shop.objects.select_related("owner").annotate(
        open_complaints=Count("complaints", filter=Q(complaints__status__in=Complaint.UNFINISHED))
    ).order_by("name", "id")
    if query:
        shops = shops.filter(Q(name__icontains=query) | Q(owner__username__icontains=query))
    if only_suspended:
        shops = shops.filter(pk__in=suspension.suspended_shop_ids())
    page, keep = _page(request, shops)
    context = {
        "page": page,
        "query": keep,
        "q": query,
        "only_suspended": only_suspended,
        "suspended_ids": set(suspension.active_suspensions().values_list("shop_id", flat=True)),
    }
    return render(request, "panel/shops.html", context)


def _render_shop(request, shop, form=None, status=200):
    context = {
        "shop": shop,
        "active": suspension.active_suspension(shop),
        "form": form or SuspendForm(),
        "suspensions": shop.suspensions.all(),
        "warnings": shop.warnings.all(),
        "complaints": shop.complaints.select_related("customer")[:20],
    }
    return render(request, "panel/shop_detail.html", context, status=status)


def _shop(pk):
    return get_object_or_404(Shop.objects.select_related("owner"), pk=pk)


@admin_required
@require_GET
def shop_detail(request, pk):
    return _render_shop(request, _shop(pk))


@admin_required
@require_POST
def shop_suspend(request, pk):
    shop = _shop(pk)
    form = SuspendForm(request.POST)
    if form.is_valid():
        try:
            suspension.suspend_shop(request.user, shop, **form.cleaned_data)
        except ModerationError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, f"{shop.name} is suspended.")
            return redirect("panel:shop_detail", pk=pk)
    return _render_shop(request, shop, form, status=400)


@admin_required
@require_POST
def shop_lift(request, pk):
    shop = _shop(pk)
    try:
        suspension.lift_suspension(request.user, shop)
    except ModerationError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"The suspension of {shop.name} was lifted.")
    return redirect("panel:shop_detail", pk=pk)


@admin_required
@require_POST
def shop_warn(request, pk):
    shop = _shop(pk)
    try:
        suspension.warn_shop(request.user, shop, request.POST.get("message", ""))
    except ModerationError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"{shop.name} was warned.")
    return redirect("panel:shop_detail", pk=pk)


@admin_required
@require_GET
def complaint_list(request):
    status = request.GET.get("status", "unfinished")
    rows = Complaint.objects.select_related("shop", "customer")
    if status in Complaint.Status.values:
        rows = rows.filter(status=status)
    elif status != "all":
        status = "unfinished"
        rows = rows.filter(status__in=Complaint.UNFINISHED).order_by("created_at", "id")  # oldest first
    page, keep = _page(request, rows)
    context = {
        "page": page,
        "query": keep,
        "status": status,
        "choices": [("unfinished", "Waiting")] + Complaint.Status.choices + [("all", "All")],
    }
    return render(request, "panel/complaints.html", context)


@admin_required
@require_GET
def complaint_detail(request, pk):
    complaint = get_object_or_404(Complaint.objects.select_related("shop", "customer", "order"), pk=pk)
    context = {
        "complaint": complaint,
        "notes": complaint.notes.all(),
        "choices": [(s, s.label) for s in complaints.NEXT_STATUSES[complaint.status]],
    }
    return render(request, "panel/complaint_detail.html", context)


@admin_required
@require_POST
def complaint_update(request, pk):
    complaint = get_object_or_404(Complaint, pk=pk)
    try:
        complaints.update_complaint(
            request.user, complaint, request.POST.get("status", ""), request.POST.get("note", "")[:500]
        )
    except ModerationError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "The complaint was updated.")
    return redirect("panel:complaint_detail", pk=pk)