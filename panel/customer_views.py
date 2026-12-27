from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import customer_required
from shops.models import Shop

from . import complaints
from .forms import ComplaintForm
from .models import Complaint


@customer_required
def report_shop(request, slug):
    # A suspended or hidden shop can still be reported by somebody who ordered from it.
    shop = get_object_or_404(Shop, slug=slug)
    if not complaints.can_report(request.user, shop):
        raise PermissionDenied

    if complaints.has_unfinished(request.user, shop):
        messages.info(request, f"You already have a complaint about {shop.name}. We are working on it.")
        return redirect("orders:order_list")

    initial = {"order": request.GET.get("order")}
    form = ComplaintForm(request.POST or None, customer=request.user, shop=shop, initial=initial)
    if request.method == "POST" and form.is_valid():
        row = form.save(commit=False)
        row.customer, row.shop = request.user, shop
        row.product_name = row.product.name if row.product else ""
        try:
            with transaction.atomic():
                row.save()
        except IntegrityError:  # the form was sent twice
            pass
        messages.success(request, "Thank you. The marketplace team will look at your report.")
        return redirect("orders:order_list")

    return render(request, "panel/report_shop.html", {"shop": shop, "form": form})