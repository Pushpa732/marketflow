from django.urls import path

from . import payment_views, shop_views, views

app_name = "panel"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("audit-log/", views.audit_log, name="audit_log"),
    path("products/", views.product_list, name="product_list"),
    path("products/<int:pk>/", views.product_detail, name="product_detail"),
    path("products/<int:pk>/moderate/", views.product_moderate, name="product_moderate"),
    path("products/<int:pk>/enable/", views.product_enable, name="product_enable"),
    path("shops/", shop_views.shop_list, name="shop_list"),
    path("shops/<int:pk>/", shop_views.shop_detail, name="shop_detail"),
    path("shops/<int:pk>/suspend/", shop_views.shop_suspend, name="shop_suspend"),
    path("shops/<int:pk>/lift/", shop_views.shop_lift, name="shop_lift"),
    path("shops/<int:pk>/warn/", shop_views.shop_warn, name="shop_warn"),
    path("payments/", payment_views.online_payments, name="online_payments"),
    path("payments/<int:pk>/refunded/", payment_views.mark_refunded, name="mark_refunded"),
    path("complaints/", shop_views.complaint_list, name="complaint_list"),
    path("complaints/<int:pk>/", shop_views.complaint_detail, name="complaint_detail"),
    path("complaints/<int:pk>/update/", shop_views.complaint_update, name="complaint_update"),
]