
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.text import slugify

from customers.models import phone_validator


class Shop(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="shops",
        limit_choices_to={"role": "seller"},
    )

    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    logo = models.ImageField(upload_to="shop_logos/", blank=True)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=100, blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    contact_email = models.EmailField(blank=True)

    is_published = models.BooleanField(default=False)
    is_active = models.BooleanField(
        default=True,
        help_text="A deactivated business is hidden from customers. Its orders and data are kept.",
    )

    delivery_charge = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        default=Decimal("60.00"),
        validators=[
            MinValueValidator(Decimal("0")),
            MaxValueValidator(Decimal("5000")),
        ],
        help_text="Flat delivery charge for one order from this shop. Enter 0 for free delivery.",
    )

    bkash_number = models.CharField(
        max_length=20,
        blank=True,
        validators=[phone_validator],
        help_text="Customers who choose bKash are asked to send money to this number.",
    )

    nagad_number = models.CharField(
        max_length=20,
        blank=True,
        validators=[phone_validator],
        help_text="Customers who choose Nagad are asked to send money to this number.",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or "shop"
            slug = base_slug
            counter = 2

            while Shop.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1

            self.slug = slug

        super().save(*args, **kwargs)

    def accepts_payment_method(self, method):
        """Cash on delivery is always accepted. bKash and Nagad need a receiving number.
        SSLCommerz is collected by the platform, so it only needs the site's credentials."""
        if method == "sslcommerz":
            return bool(settings.SSLCOMMERZ_STORE_ID and settings.SSLCOMMERZ_STORE_PASSWORD)
        if method == "cod":
            return True
        if method == "bkash":
            return bool(self.bkash_number)
        if method == "nagad":
            return bool(self.nagad_number)
        return False

    @property
    def low_stock_count(self):
        return self.products.filter(
            stock__lte=models.F("low_stock_threshold")
        ).count()

    @property
    def pending_order_count(self):
        return self.orders.filter(status="pending").count()

    def __str__(self):
        return self.name