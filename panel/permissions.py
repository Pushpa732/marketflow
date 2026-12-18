from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def is_platform_admin(user):
    """A platform administrator: role 'admin', or a superuser (created with createsuperuser).

    Staff status alone is not enough, and a deactivated account never counts.
    """
    if not user.is_authenticated or not user.is_active:
        return False
    return getattr(user, "role", "") == "admin" or user.is_superuser


def admin_required(view_func):
    """Visitors go to the login page. Everybody who is not a platform administrator gets 403."""

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not is_platform_admin(request.user):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapper