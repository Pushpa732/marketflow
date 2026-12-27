from django.conf import settings
from django.db import models
from django.utils import timezone


class AuditLog(models.Model):
    """A permanent record of something an administrator did. Entries can be read, never changed or deleted."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    actor_name = models.CharField(max_length=150)  # kept even if the account is deleted later
    action = models.CharField(max_length=60, db_index=True)  # for example "admin.login", "product.disable"
    target_type = models.CharField(max_length=60, blank=True)  # for example "shops.shop"
    target_id = models.PositiveIntegerField(null=True, blank=True)
    target_label = models.CharField(max_length=200, blank=True)  # the name at that time
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["target_type", "target_id"])]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("Audit log entries cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Audit log entries cannot be deleted.")

    def __str__(self):
        return f"{self.actor_name}: {self.action}"

MAX_NOTE_LENGTH = 500


class ProductModeration(models.Model):
    """A product the administrator has switched off.

    While this row exists the product cannot be published (see signals.py).
    No row means the product is not restricted.
    """

    class State(models.TextChoices):
        DISABLED = "disabled", "Disabled"
        REMOVED = "removed", "Removed"

    class Reason(models.TextChoices):
        PROHIBITED = "prohibited", "Prohibited item"
        RESTRICTED = "restricted", "Restricted goods"
        COUNTERFEIT = "counterfeit", "Counterfeit or fake"
        MISLEADING = "misleading", "Misleading description"
        INAPPROPRIATE = "inappropriate", "Inappropriate content"
        OTHER = "other", "Other"

    product = models.OneToOneField("catalog.Product", on_delete=models.CASCADE, related_name="moderation")
    state = models.CharField(max_length=10, choices=State.choices)
    reason = models.CharField(max_length=20, choices=Reason.choices)
    note = models.CharField(max_length=MAX_NOTE_LENGTH, blank=True)
    was_published = models.BooleanField(default=False)  # so "enable" can put the product back as it was
    moderated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    moderated_by_name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]

    def __str__(self):
        return f"{self.get_state_display()}: {self.product_id} ({self.get_reason_display()})"


class Suspension(models.Model):
    """A shop switched off by the administrator. Old rows are kept as history."""

    class Reason(models.TextChoices):
        PROHIBITED = "prohibited", "Prohibited items"
        RESTRICTED = "restricted", "Restricted goods"
        COUNTERFEIT = "counterfeit", "Counterfeit or fake goods"
        FRAUD = "fraud", "Fraud or cheating customers"
        COMPLAINTS = "complaints", "Repeated complaints"
        OTHER = "other", "Other"

    shop = models.ForeignKey("shops.Shop", on_delete=models.PROTECT, related_name="suspensions")
    reason = models.CharField(max_length=20, choices=Reason.choices)
    note = models.CharField(max_length=MAX_NOTE_LENGTH, blank=True)
    ends_on = models.DateField(null=True, blank=True)  # the last suspended day; empty means until lifted
    created_by_name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)
    lifted_at = models.DateTimeField(null=True, blank=True)
    lifted_by_name = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    @property
    def is_active(self):
        return self.lifted_at is None and (self.ends_on is None or self.ends_on >= timezone.localdate())

    def __str__(self):
        return f"Suspension of shop {self.shop_id} ({self.get_reason_display()})"


class ShopWarning(models.Model):
    """A notice to the shop owner. It stays on their pages until they acknowledge it."""

    shop = models.ForeignKey("shops.Shop", on_delete=models.PROTECT, related_name="warnings")
    message = models.CharField(max_length=MAX_NOTE_LENGTH)
    created_by_name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class Complaint(models.Model):
    class Reason(models.TextChoices):
        NOT_DELIVERED = "not_delivered", "Order not delivered"
        NOT_AS_DESCRIBED = "not_as_described", "Product not as described"
        FAKE = "fake", "Fake or counterfeit product"
        PROHIBITED = "prohibited", "Prohibited or restricted item"
        PAYMENT = "payment", "Payment or refund problem"
        BEHAVIOUR = "behaviour", "Bad behaviour"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        UNDER_REVIEW = "under_review", "Under review"
        RESOLVED = "resolved", "Resolved"
        DISMISSED = "dismissed", "Dismissed"

    UNFINISHED = [Status.OPEN, Status.UNDER_REVIEW]

    shop = models.ForeignKey("shops.Shop", on_delete=models.PROTECT, related_name="complaints")
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="complaints")
    order = models.ForeignKey("orders.Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    product_name = models.CharField(max_length=150, blank=True)  # kept even if the product is deleted
    reason = models.CharField(max_length=20, choices=Reason.choices)
    details = models.TextField(max_length=2000)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "shop"],
                condition=models.Q(status__in=["open", "under_review"]),
                name="one_unfinished_complaint_per_customer_and_shop",
            )
        ]

    def __str__(self):
        return f"Complaint #{self.pk}"


class ComplaintNote(models.Model):
    """What the administrator wrote while working on a complaint. Never shown to sellers or customers."""

    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name="notes")
    author_name = models.CharField(max_length=150)
    text = models.CharField(max_length=MAX_NOTE_LENGTH)
    status = models.CharField(max_length=12, choices=Complaint.Status.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]