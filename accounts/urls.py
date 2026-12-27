from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.urls import path, reverse_lazy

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
    path(
        "password/",
        login_required(auth_views.PasswordChangeView.as_view(
            template_name="accounts/my_password.html",
            success_url=reverse_lazy("accounts:my_password_done"),
        )),
        name="my_password",
    ),
    path(
        "password/done/",
        auth_views.PasswordChangeDoneView.as_view(template_name="accounts/password_changed.html"),
        name="my_password_done",
    ),
    path(
        "reset/",
        auth_views.PasswordResetView.as_view(
            template_name="accounts/reset_request.html",
            email_template_name="accounts/reset_email.txt",
            success_url=reverse_lazy("accounts:password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "reset/sent/",
        auth_views.PasswordResetDoneView.as_view(template_name="accounts/reset_sent.html"),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="accounts/reset_confirm.html",
            success_url=reverse_lazy("accounts:password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset/complete/",
        auth_views.PasswordResetCompleteView.as_view(template_name="accounts/reset_complete.html"),
        name="password_reset_complete",
    ),
]