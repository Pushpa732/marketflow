
from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from catalog.models import Category, Product
from shops.charts import daily_sales, status_breakdown
from shops.models import Shop

from . import moderation
from .forms import ModerationForm
from .models import AuditLog, ProductModeration
from .permissions import admin_required
from .stats import attention_counts, platform_overview

AUDIT_PAGE_SIZE = 25
PRODUCT_PAGE_SIZE = 25
HISTORY_SHOWN = 20


# ---------------------------------------------------------------- dashboard and audit log
@admin_required
@require_GET
def dashboard(request):
    shop_ids = list(Shop.objects.values_list("pk", flat=True))
    context = {
        "stats": platform_overview(),
        "attention": attention_counts(),
        "charts": {"daily": daily_sales(shop_ids), "statuses": status_breakdown(shop_ids)},
    }
    return render(request, "panel/dashboard.html", context)


def _date(value):
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


@admin_required
@require_GET
def audit_log(request):
    entries = AuditLog.objects.all()

    action = request.GET.get("action", "").strip()[:60]
    actor = request.GET.get("actor", "").strip()[:150]
    start = _date(request.GET.get("from", ""))
    end = _date(request.GET.get("to", ""))

    if action:
        entries = entries.filter(action=action)
    if actor:
        entries = entries.filter(actor_name__icontains=actor)
    if start:
        entries = entries.filter(created_at__date__gte=start)
    if end:
        entries = entries.filter(created_at__date__lte=end)

    page = Paginator(entries, AUDIT_PAGE_SIZE).get_page(request.GET.get("page"))
    keep = request.GET.copy()
    keep.pop("page", None)

    context = {
        "page": page,
        "actions": list(AuditLog.objects.order_by().values_list("action", flat=True).distinct().order_by("action")),
        "filters": {"action": action, "actor": actor, "from": start.isoformat() if start else "", "to": end.isoformat() if end else ""},
        "query": keep.urlencode(),
    }
    return render(request, "panel/audit_log.html", context)


# ---------------------------------------------------------------- product moderation
STATUS_CHOICES = [
    ("", "All products"),
    ("published", "Published"),
    ("draft", "Draft"),
    ("disabled", "Disabled by admin"),
    ("removed", "Removed by admin"),
]
SORTS = {
    "newest": ("-created_at", "-id"),
    "oldest": ("created_at", "id"),
    "price_low": ("price", "id"),
    "price_high": ("-price", "-id"),
    "name": ("name", "id"),
}
SORT_CHOICES = [
    ("newest", "Newest first"),
    ("oldest", "Oldest first"),
    ("price_low", "Price: low to high"),
    ("price_high", "Price: high to low"),
    ("name", "Name"),
]


def _number(value):
    """A whole number from the address bar, or None."""
    return int(value) if value.isdigit() and len(value) < 10 else None


def _price(value):
    try:
        price = Decimal(value.strip())
    except (InvalidOperation, AttributeError):
        return None
    return price if price.is_finite() and price >= 0 else None


def _filtered_products(request):
    products = Product.objects.select_related("shop", "shop__owner", "category", "moderation")

    query = request.GET.get("q", "").strip()[:100]
    shop = _number(request.GET.get("shop", ""))
    category = _number(request.GET.get("category", ""))
    status = request.GET.get("status", "")
    lowest = _price(request.GET.get("min", ""))
    highest = _price(request.GET.get("max", ""))
    sort = request.GET.get("sort", "newest")
    sort = sort if sort in SORTS else "newest"

    if query:
        products = products.filter(Q(name__icontains=query) | Q(shop__name__icontains=query))
    if shop:
        products = products.filter(shop_id=shop)
    if category:
        products = products.filter(category_id=category)
    if lowest is not None:
        products = products.filter(price__gte=lowest)
    if highest is not None:
        products = products.filter(price__lte=highest)

    if status == "published":
        products = products.filter(is_published=True, moderation__isnull=True)
    elif status == "draft":
        products = products.filter(is_published=False, moderation__isnull=True)
    elif status in ("disabled", "removed"):
        products = products.filter(moderation__state=status)
    else:
        status = ""

    filters = {
        "q": query,
        "shop": shop or "",
        "category": category or "",
        "status": status,
        "min": "" if lowest is None else str(lowest),
        "max": "" if highest is None else str(highest),
        "sort": sort,
    }
    return products.order_by(*SORTS[sort]), filters


@admin_required
@require_GET
def product_list(request):
    products, filters = _filtered_products(request)
    page = Paginator(products, PRODUCT_PAGE_SIZE).get_page(request.GET.get("page"))
    keep = request.GET.copy()
    keep.pop("page", None)

    counted = Product.objects.aggregate(
        n_all=Count("id"),
        n_disabled=Count("id", filter=Q(moderation__state=ProductModeration.State.DISABLED)),
        n_removed=Count("id", filter=Q(moderation__state=ProductModeration.State.REMOVED)),
    )
    context = {
        "page": page,
        "filters": filters,
        "query": keep.urlencode(),
        "counts": {"all": counted["n_all"], "disabled": counted["n_disabled"], "removed": counted["n_removed"]},
        "shops": Shop.objects.order_by("name").only("id", "name"),
        "categories": Category.objects.order_by("name").only("id", "name"),
        "status_choices": STATUS_CHOICES,
        "sort_choices": SORT_CHOICES,
    }
    return render(request, "panel/products.html", context)


def _product_or_404(pk):
    return get_object_or_404(Product.objects.select_related("shop", "shop__owner", "category", "moderation"), pk=pk)


def _render_product(request, product, form=None, status=200):
    restriction = ProductModeration.objects.filter(product=product).first()
    if form is None:
        initial = {"action": restriction.state, "reason": restriction.reason, "note": restriction.note} if restriction else {}
        form = ModerationForm(initial=initial)
    history = AuditLog.objects.filter(target_type="catalog.product", target_id=product.pk)[:HISTORY_SHOWN]
    context = {"product": product, "restriction": restriction, "form": form, "history": history}
    return render(request, "panel/product_detail.html", context, status=status)


@admin_required
@require_GET
def product_detail(request, pk):
    return _render_product(request, _product_or_404(pk))


@admin_required
@require_POST
def product_moderate(request, pk):
    product = _product_or_404(pk)
    form = ModerationForm(request.POST)
    if not form.is_valid():
        return _render_product(request, product, form, status=400)

    try:
        moderation.restrict_product(
            request.user, product, form.cleaned_data["action"], form.cleaned_data["reason"], form.cleaned_data["note"]
        )
    except moderation.ModerationError as error:
        form.add_error(None, str(error))
        return _render_product(request, product, form, status=400)

    verb = "removed" if form.cleaned_data["action"] == ProductModeration.State.REMOVED else "disabled"
    messages.success(request, f"{product.name} was {verb}. It is hidden from customers and the seller can see why.")
    return redirect("panel:product_detail", pk=product.pk)


@admin_required
@require_POST
def product_enable(request, pk):
    product = _product_or_404(pk)
    try:
        moderation.lift_restriction(request.user, product)
    except moderation.ModerationError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"{product.name} can be sold again.")
    return redirect("panel:product_detail", pk=product.pk)