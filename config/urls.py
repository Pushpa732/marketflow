from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("my/", include("customers.urls")),
    path("seller/", include("shops.urls")),
    path("seller/products/", include("catalog.urls")),
    path("cart/", include("cart.urls")),
    path("", include("orders.urls")),
    path("", include("payments.urls")),
    path("", include("delivery.urls")),
    path("", include("reviews.urls")),
    path("", include("reports.urls")),
    path("", include("ai_assistant.urls")),
    path("", include("marketplace.urls")),
    path("panel/", include("panel.urls")),
    path("panel/commission/", include("commission.urls")),
    path("seller/commission/", include("commission.seller_urls")),
    path("seller/moderation/", include("panel.seller_urls")),
    path("report/", include("panel.customer_urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)