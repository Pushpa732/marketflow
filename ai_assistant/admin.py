from django.contrib import admin

from .models import AIUsage


@admin.register(AIUsage)
class AIUsageAdmin(admin.ModelAdmin):
    list_display = ("user", "feature", "succeeded", "created_at")
    list_filter = ("feature", "succeeded")
    search_fields = ("user__username",)