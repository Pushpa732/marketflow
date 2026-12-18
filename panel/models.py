from django.conf import settings
from django.db import models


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