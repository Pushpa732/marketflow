from decimal import Decimal

from django.urls import reverse

from orders.models import Order

from .test_businesses import BusinessTestBase


class UpgradeJourneyTests(BusinessTestBase):
    def check_out(self):
        page = self.client.get(self.url)
        return self.client.post(
            self.url,
            {"address": str(self.home.pk), "expected_total": str(page.context["summary"]["grand_total"]), "agree_terms": "yes"},
        )

    def test_one_checkout_with_products_of_two_businesses_of_the_same_seller(self):
        # The customer fills one cart with products of two businesses owned by seller1.
        self.login("cust")
        self.add(self.shirt, 1)
        self.add(self.gadget, 2)
        self.assertRedirects(self.check_out(), reverse("orders:order_list"))

        first = Order.objects.get(shop=self.shop1)
        third = Order.objects.get(shop=self.shop3)
        self.assertEqual(Order.objects.count(), 2)
        self.assertEqual(first.total, Decimal("510.00"))
        self.assertEqual(third.total, Decimal("1060.00"))

        # Placing an order does not touch the stock. That happens when the seller confirms it.
        self.shirt.refresh_from_db()
        self.gadget.refresh_from_db()
        self.assertEqual((self.shirt.stock, self.gadget.stock), (10, 20))

        mine = self.client.get(reverse("orders:order_list"))
        self.assertContains(mine, first.order_number)
        self.assertContains(mine, third.order_number)
        self.client.logout()

        # The seller sees each order only inside its own business.
        self.login("seller1")
        list_url = reverse("orders:seller_order_list")
        dashboard_url = reverse("shops:seller_dashboard")

        self.select(self.shop1)
        page = self.client.get(list_url)
        self.assertContains(page, first.order_number)
        self.assertNotContains(page, third.order_number)
        self.assertEqual(self.client.get(dashboard_url).context["stats"]["pending"], 1)

        self.select(self.shop3)
        page = self.client.get(list_url)
        self.assertContains(page, third.order_number)
        self.assertNotContains(page, first.order_number)
        self.assertEqual(self.client.get(dashboard_url).context["stats"]["pending"], 1)

        # The overview adds both businesses. Pending orders are not sales yet.
        overview = self.client.get(reverse("shops:overview")).context["data"]
        self.assertEqual((overview["orders_total"], overview["pending"]), (2, 2))
        self.assertEqual(overview["revenue"], Decimal("0.00"))
        self.client.logout()

        # Another seller sees none of it.
        self.login("seller2")
        page = self.client.get(list_url)
        self.assertNotContains(page, first.order_number)
        self.assertNotContains(page, third.order_number)
        self.assertEqual(self.client.get(dashboard_url).context["stats"]["orders_total"], 0)