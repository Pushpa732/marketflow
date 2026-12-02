from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import customer_required
from orders.models import OrderItem

from .forms import ReviewForm
from .models import Review
from .services import (
    ReviewError,
    check_can_review,
    create_review,
    reviewable_items,
    update_review,
)


@customer_required
def my_reviews(request):
    context = {
        "waiting": reviewable_items(request.user),
        "reviews": request.user.reviews.select_related("shop", "order_item"),
    }
    return render(request, "reviews/my_reviews.html", context)


@customer_required
def write_review(request, item_id):
    # Only items from the customer's own orders can be found here.
    item = get_object_or_404(
        OrderItem.objects.select_related("order", "order__shop", "product"),
        pk=item_id,
        order__customer=request.user,
    )
    review = Review.objects.filter(order_item=item).first()

    if review is None:
        error = check_can_review(request.user, item)
        if error:
            messages.error(request, error)
            return redirect("reviews:my_reviews")
    elif not review.is_visible:
        messages.error(
            request, "This review was hidden by an administrator and can no longer be edited."
        )
        return redirect("reviews:my_reviews")

    if request.method == "POST":
        form = ReviewForm(request.POST)
        if form.is_valid():
            rating = form.cleaned_data["rating"]
            comment = form.cleaned_data["comment"]
            try:
                if review is None:
                    create_review(request.user, item.pk, rating, comment)
                else:
                    update_review(request.user, item.pk, rating, comment)
            except ReviewError as error:
                form.add_error(None, str(error))
            else:
                messages.success(request, "Thank you! Your review was saved.")
                return redirect("reviews:my_reviews")
    else:
        initial = {"rating": str(review.rating), "comment": review.comment} if review else None
        form = ReviewForm(initial=initial)

    return render(request, "reviews/review_form.html", {"form": form, "item": item, "review": review})