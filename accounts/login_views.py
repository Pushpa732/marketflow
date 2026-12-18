from django.contrib.auth import views as auth_views
from django.urls import reverse

from .forms import LoginForm


class RoleAwareLoginView(auth_views.LoginView):
    """Log in. A safe ?next= address always wins; otherwise sellers go to their dashboard."""

    template_name = "accounts/login.html"
    authentication_form = LoginForm

    def get_default_redirect_url(self):
        user = self.request.user
        if user.is_authenticated and (getattr(user, "role", "") == "admin" or user.is_superuser):
            return reverse("panel:dashboard")
        if user.is_authenticated and getattr(user, "is_seller", False):
            return reverse("shops:seller_dashboard")
        return super().get_default_redirect_url()