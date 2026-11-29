from django.core.validators import RegexValidator
from django.db import models

tracking_number_validator = RegexValidator(
    regex=r"^[A-Za-z0-9-]{4,40}$",
    message="Use 4 to 40 letters, numbers, or hyphens.",
)


class Delivery(models.Model):
    class Status(models.TextChoices):
        PREPARING = "preparing", "Preparing"
        IN_TRANSIT = "in_transit", "On the way"
        DELIVERED = "delivered", "Delivered"
        FAILED = "failed", "Delivery failed"

    order = models.OneToOneField(
        "orders.Order",
        on_delete=models.CASCADE,
        related_name="delivery",
    )
    courier = models.CharField(max_length=100, blank=True)
    tracking_number = models.CharField(
        max_length=40, blank=True, validators=[tracking_number_validator]
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PREPARING)
    note = models.CharField(max_length=200, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "deliveries"

    def __str__(self):
        return f"{self.order.order_number}: {self.get_status_display()}"