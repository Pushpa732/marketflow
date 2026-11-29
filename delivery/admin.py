from django.contrib import admin

from .models import Delivery


@admin.register(Delivery)
class DeliveryAdmin(admin.ModelAdmin):
    list_display = ("order", "courier", "tracking_number", "status", "shipped_at", "delivered_at")
    list_filter = ("status",)
    search_fields = ("order__order_number", "courier", "tracking_number")
    readonly_fields = ("shipped_at", "delivered_at", "created_at", "updated_at")