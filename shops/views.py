from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import seller_required
from panel.suspension import BLOCKED_MESSAGE, owner_is_suspended

from .forms import ShopForm
from .helpers import current_shop, select_shop


@seller_required
def shop_profile(request):
    """Edit the business you are working on. A seller with no business creates the first one here."""
    shop = current_shop(request)

    if request.method == "POST":
        form = ShopForm(request.POST, request.FILES, instance=shop, owner=request.user)
        if form.is_valid():
            shop = form.save(commit=False)
            shop.owner = request.user
            shop.save()
            select_shop(request, shop)
            messages.success(request, "Your shop profile has been saved.")
            return redirect("shops:seller_dashboard")
    else:
        form = ShopForm(instance=shop, owner=request.user)

    return render(request, "shops/shop_form.html", {"form": form, "shop": shop})


@seller_required
@require_POST
def toggle_publish(request):
    shop = current_shop(request)
    if shop is None:
        raise Http404("You have no business yet.")

    if shop.is_published:
        shop.is_published = False
        messages.success(request, "Your shop is now hidden (draft).")
    elif owner_is_suspended(request.user):
        messages.error(request, BLOCKED_MESSAGE)
    elif not shop.is_active:
        messages.error(request, "Reactivate this business before publishing it.")
    elif not shop.description.strip():
        messages.error(request, "Please add a shop description before publishing.")
    else:
        shop.is_published = True
        messages.success(request, "Your shop is now published.")

    shop.save()
    return redirect("shops:seller_dashboard")