from django.db import IntegrityError, transaction

from orders.models import Order, OrderItem

from .models import COMMENT_MAX_LENGTH, Review


class ReviewError(Exception):
    """Raised when a review is not allowed or its content is not valid."""


def check_can_review(customer, order_item):
    """Return an explanation if the customer may not review this item, otherwise None."""
    order = order_item.order
    if order.customer_id != customer.pk:
        return "You can only review products you bought."
    if order.status != Order.Status.COMPLETED:
        return "You can review a product after your order is completed."
    if Review.objects.filter(order_item=order_item).exists():
        return "You have already reviewed this product."
    return None


def reviewable_items(customer):
    """The customer's purchased items that can still be reviewed, newest first."""
    return (
        OrderItem.objects.filter(
            order__customer=customer,
            order__status=Order.Status.COMPLETED,
            review__isnull=True,
        )
        .select_related("order", "order__shop", "product")
        .order_by("-order__created_at", "-id")
    )


def _parse_rating(value):
    try:
        rating = int(str(value).strip())
    except (TypeError, ValueError):
        raise ReviewError("Please choose a rating from 1 to 5.")
    if not 1 <= rating <= 5:
        raise ReviewError("Please choose a rating from 1 to 5.")
    return rating


def _clean_comment(value):
    comment = (value or "").strip()
    if len(comment) > COMMENT_MAX_LENGTH:
        raise ReviewError(f"Your review can have at most {COMMENT_MAX_LENGTH} characters.")
    return comment


def create_review(customer, order_item_id, rating, comment=""):
    """Create a review for one purchased item, after checking every rule."""
    rating = _parse_rating(rating)
    comment = _clean_comment(comment)

    with transaction.atomic():
        # Lock the item so two quick requests cannot both pass the checks.
        item = (
            OrderItem.objects.select_for_update(of=("self",))
            .select_related("order", "product")
            .filter(pk=order_item_id, order__customer=customer)
            .first()
        )
        if item is None:
            raise ReviewError("You can only review products you bought.")

        error = check_can_review(customer, item)
        if error:
            raise ReviewError(error)

        try:
            with transaction.atomic():
                return Review.objects.create(
                    order_item=item,
                    customer=customer,
                    shop=item.order.shop,
                    product=item.product,
                    rating=rating,
                    comment=comment,
                )
        except IntegrityError:
            raise ReviewError("You have already reviewed this product.")

            

def update_review(customer, order_item_id, rating, comment=""):
    """Change the rating and comment of the customer's own review."""
    rating = _parse_rating(rating)
    comment = _clean_comment(comment)

    with transaction.atomic():
        review = (
            Review.objects.select_for_update()
            .filter(order_item_id=order_item_id, customer=customer)
            .first()
        )
        if review is None:
            raise ReviewError("Review not found.")
        if not review.is_visible:
            raise ReviewError(
                "This review was hidden by an administrator and can no longer be edited."
            )

        review.rating = rating
        review.comment = comment
        review.save(update_fields=["rating", "comment", "updated_at"])

    return review