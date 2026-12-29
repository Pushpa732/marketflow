from django.contrib.auth import get_user_model
from django.urls import reverse

from orders.models import Order
from orders.tests import CheckoutTestBase

from . import moderation

User = get_user_model()


class DisabledProductCannotBeBoughtTests(CheckoutTestBase):
    def test_a_product_disabled_while_it_is_in_the_cart_cannot_be_checked_out(self):
        self.login("cust")
        self.client.post(reverse("cart:add", args=[self.shirt.pk]), {"quantity": 1})

        admin = User.objects.create_user(username="co_admin", password="StrongPass#2026", role="admin")
        moderation.restrict_product(admin, self.shirt, "disabled", "prohibited", "")

        self.assertEqual(self.client.get(reverse("cart:detail")).status_code, 200)
        self.client.post(reverse("orders:checkout"), {"address": str(self.home.pk), "expected_total": "510.00", "agree_terms": "yes"})
        self.assertEqual(Order.objects.count(), 0)