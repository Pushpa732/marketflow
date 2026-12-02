from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxLengthValidator, MaxValueValidator, MinValueValidator
from django.db import models

from orders.models import Order

COMMENT_MAX_LENGTH = 1000


class Review(models.Model):
    order_item = models.OneToOneField(
        "orders.OrderItem",
        on_delete=models.CASCADE,
        related_name="review",
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reviews",
    )
    shop = models.ForeignKey(
        "shops.Shop",
        on_delete=models.PROTECT,
        related_name="reviews",
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviews",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True, validators=[MaxLengthValidator(COMMENT_MAX_LENGTH)])
    is_visible = models.BooleanField(
        default=True,
        help_text="Untick to hide an inappropriate review. Hidden reviews are not shown or counted.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5),
                name="review_rating_between_1_and_5",
            )
        ]
        indexes = [
            models.Index(fields=["shop", "is_visible"]),
            models.Index(fields=["product", "is_visible"]),
        ]

    def clean(self):
        """Keep the review consistent with the order it belongs to."""
        if not self.order_item_id:
            return
        order = self.order_item.order
        if self.customer_id != order.customer_id:
            raise ValidationError("The customer must be the customer who placed the order.")
        if self.shop_id != order.shop_id:
            raise ValidationError("The shop must be the shop that received the order.")
        if order.status != Order.Status.COMPLETED:
            raise ValidationError("A review needs a completed order.")

    def __str__(self):
        return f"{self.rating} stars for {self.order_item.product_name}"