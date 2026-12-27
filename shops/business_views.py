from django.contrib import messages
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.decorators import seller_required
from panel.models import ProductModeration
from panel.suspension import BLOCKED_MESSAGE, owner_is_suspended

from .dashboard import business_rows
from .forms import ShopForm
from .helpers import MAX_SHOPS_PER_SELLER, current_shop, owned_shops, select_shop
from .models import Shop


def _own_shop_or_404(request, pk):
    """The business with this number, only if it belongs to the logged-in seller."""
    return get_object_or_404(Shop, pk=pk, owner=request.user)


@seller_required
def business_list(request):
    rows = business_rows(request.user)
    current = current_shop(request)
    context = {
        "rows": rows,
        "current_id": current.pk if current else None,
        "max_shops": MAX_SHOPS_PER_SELLER,
        "can_add": len(rows) < MAX_SHOPS_PER_SELLER,
    }
    return render(request, "shops/business_list.html", context)


@seller_required
def business_create(request):
    if owner_is_suspended(request.user):
        messages.error(request, BLOCKED_MESSAGE)
        return redirect("shops:business_list")

    if owned_shops(request.user).count() >= MAX_SHOPS_PER_SELLER:
        messages.error(request, f"You can have at most {MAX_SHOPS_PER_SELLER} businesses.")
        return redirect("shops:business_list")

    if request.method == "POST":
        form = ShopForm(request.POST, request.FILES, owner=request.user)
        if form.is_valid():
            shop = form.save(commit=False)
            shop.owner = request.user
            shop.save()
            select_shop(request, shop)
            messages.success(request, f"{shop.name} was created. You are now working on it.")
            return redirect("shops:seller_dashboard")
    else:
        form = ShopForm(owner=request.user)

    return render(request, "shops/shop_form.html", {"form": form, "shop": None})


@seller_required
def business_edit(request, pk):
    shop = _own_shop_or_404(request, pk)

    if request.method == "POST":
        form = ShopForm(request.POST, request.FILES, instance=shop, owner=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f"{shop.name} was saved.")
            return redirect("shops:business_list")
    else:
        form = ShopForm(instance=shop, owner=request.user)

    return render(request, "shops/shop_form.html", {"form": form, "shop": shop})


@seller_required
@require_POST
def business_select(request, pk):
    shop = _own_shop_or_404(request, pk)
    select_shop(request, shop)
    messages.success(request, f"Now working on {shop.name}.")

    target = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        target = ""
    return redirect(target or "shops:seller_dashboard")


@seller_required
@require_POST
def business_deactivate(request, pk):
    shop = _own_shop_or_404(request, pk)
    shop.is_active = False
    shop.is_published = False
    shop.save(update_fields=["is_active", "is_published"])
    messages.success(
        request,
        f"{shop.name} was deactivated and hidden from customers. Its orders and data are kept.",
    )
    return redirect("shops:business_list")


@seller_required
@require_POST
def business_activate(request, pk):
    shop = _own_shop_or_404(request, pk)
    shop.is_active = True
    shop.save(update_fields=["is_active"])
    messages.success(request, f"{shop.name} is active again. It is still a draft until you publish it.")
    return redirect("shops:business_list")


@seller_required
def business_delete(request, pk):
    shop = _own_shop_or_404(request, pk)
    order_total = shop.orders.count()

    if request.method == "POST":
        if order_total:
            messages.error(
                request, f"{shop.name} has orders, so it cannot be deleted. Deactivate it instead."
            )
            return redirect("shops:business_list")
        name = shop.name
        if ProductModeration.objects.filter(product__shop=shop).exists():
            messages.error(
                request, f"{name} has products switched off by the administrator, so it cannot be deleted."
            )
            return redirect("shops:business_list")
        try:
            shop.delete()
        except ProtectedError:
            messages.error(request, f"{name} cannot be deleted. Deactivate it instead.")
            return redirect("shops:business_list")
        messages.success(request, f"{name} and its products were deleted.")
        return redirect("shops:business_list")

    context = {"shop": shop, "order_total": order_total, "product_total": shop.products.count()}
    return render(request, "shops/business_confirm_delete.html", context)