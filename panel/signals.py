from django.contrib.auth.signals import user_logged_in
from django.db.models.signals import pre_save
from django.dispatch import receiver

from catalog.models import Product

from .audit import record
from .models import ProductModeration
from .permissions import is_platform_admin


@receiver(user_logged_in)
def log_admin_sign_in(sender, request, user, **kwargs):
    if is_platform_admin(user):
        record(user, "admin.login", details="Signed in")


@receiver(pre_save, sender=Product)
def keep_restricted_products_hidden(sender, instance, **kwargs):
    """A product the administrator switched off cannot be published again by the seller.

    It does not matter how the seller tries (the product form, a CSV file, anything that calls save()):
    the product simply stays unpublished until the administrator enables it again.
    """
    if instance.pk and instance.is_published and ProductModeration.objects.filter(product_id=instance.pk).exists():
        instance.is_published = False