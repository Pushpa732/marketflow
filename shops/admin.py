from django.contrib import admin

from .models import Shop


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "category", "is_published", "is_active", "created_at")
    list_filter = ("is_published", "is_active", "category")
    search_fields = ("name", "owner__username")