from django.conf import settings
from django.db import models


class AIUsage(models.Model):
    """One AI request. The text of the request and the answer are never stored."""

    class Feature(models.TextChoices):
        DESCRIPTION = "description", "Product description"
        DISCOVERY = "discovery", "Product discovery"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_usage",
    )
    feature = models.CharField(max_length=20, choices=Feature.choices)
    succeeded = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "AI usage"
        verbose_name_plural = "AI usage"
        indexes = [
            models.Index(fields=["user", "feature", "created_at"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.user} {self.feature} {'ok' if self.succeeded else 'failed'}"
