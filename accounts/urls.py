from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .account_views import SellerPasswordChangeView, account_settings
from .decorators import seller_required
from .login_views import RoleAwareLoginView

app_name = "accounts"

urlpatterns = [
    path("register/", views.register, name="register"),
    path("login/", RoleAwareLoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("settings/", account_settings, name="account_settings"),
    path(
        "settings/password/",
        seller_required(SellerPasswordChangeView.as_view()),
        name="password_change",
    ),
]