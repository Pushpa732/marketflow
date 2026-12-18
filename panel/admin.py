from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Read-only, even for superusers."""

    list_display = ("created_at", "actor_name", "action", "target_label")
    list_filter = ("action",)
    search_fields = ("actor_name", "action", "target_label", "details")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False