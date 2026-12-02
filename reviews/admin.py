from django.contrib import admin

from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("order_item", "shop", "customer", "rating", "is_visible", "created_at")
    list_filter = ("rating", "is_visible", "shop")
    search_fields = ("order_item__product_name", "customer__username", "comment")
    readonly_fields = ("created_at", "updated_at")
    actions = ["hide_reviews", "show_reviews"]

    @admin.action(description="Hide selected reviews")
    def hide_reviews(self, request, queryset):
        count = queryset.update(is_visible=False)
        self.message_user(request, f"{count} review(s) hidden.")

    @admin.action(description="Show selected reviews")
    def show_reviews(self, request, queryset):
        count = queryset.update(is_visible=True)
        self.message_user(request, f"{count} review(s) shown.")