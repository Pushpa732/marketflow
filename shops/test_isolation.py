from decimal import Decimal

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from catalog.models import Product
from orders.models import Order

from .models import Shop
from .test_businesses import BusinessTestBase

PAGES = [
    "shops:seller_dashboard",
    "shops:overview",
    "shops:business_list",
    "catalog:product_list",
    "orders:seller_order_list",
    "reports:sales_report",
    "reports:products_report",
    "reports:customers_report",
    "accounts:account_settings",
]


class NoLeakageTests(BusinessTestBase):
    """seller1 owns Rahim Fashion and Rahim Electronics. seller2 owns Karim Books and Karim Gadgets."""

    def setUp(self):
        super().setUp()
        self.shop4 = Shop.objects.create(
            owner=self.seller2, name="Karim Gadgets", description="Gadgets", is_published=True
        )
        Product.objects.create(
            shop=self.shop4, name="Secret Karim Gadget", price=Decimal("700.00"), stock=3, is_published=True
        )
        self.alpha = self.make_order(self.shop1, Order.Status.COMPLETED, "510.00", name="Alpha Buyer")
        self.beta = self.make_order(self.shop3, Order.Status.CONFIRMED, "560.00", name="Beta Buyer")
        self.gamma = self.make_order(self.shop2, Order.Status.COMPLETED, "400.00", name="Gamma Buyer")
        self.delta = self.make_order(self.shop4, Order.Status.PENDING, "760.00", name="Delta Buyer")

        self.businesses = {
            "seller1": [(self.shop1, self.alpha), (self.shop3, self.beta)],
            "seller2": [(self.shop2, self.gamma), (self.shop4, self.delta)],
        }
        self.foreign_markers = {
            "seller1": [
                "Karim Books", "Karim Gadgets", "Story Novel", "Secret Karim Gadget",
                "Gamma Buyer", "Delta Buyer", self.gamma.order_number, self.delta.order_number,
            ],
            "seller2": [
                "Rahim Fashion", "Rahim Electronics", "Blue T-Shirt", "Phone Charger",
                "Alpha Buyer", "Beta Buyer", self.alpha.order_number, self.beta.order_number,
            ],
        }

    def test_no_seller_page_shows_another_sellers_data(self):
        today = timezone.localdate().isoformat()
        for username, owned in self.businesses.items():
            self.client.logout()
            self.login(username)
            for shop, own_order in owned:
                self.select(shop)

                pages = {name: self.client.get(reverse(name)) for name in PAGES}
                pages["sales_csv"] = self.client.get(
                    reverse("reports:sales_report"), {"export": "csv", "start": today, "end": today}
                )

                # Positive control: the test is not empty, the seller does see their own order.
                self.assertContains(pages["orders:seller_order_list"], own_order.order_number)

                for name, response in pages.items():
                    self.assertEqual(response.status_code, 200, f"{username} {shop.name} {name}")
                    body = response.content.decode("utf-8-sig")
                    for marker in self.foreign_markers[username]:
                        with self.subTest(seller=username, business=shop.name, page=name, marker=marker):
                            self.assertNotIn(marker, body)


class QueryGrowthTests(BusinessTestBase):
    def count_queries(self, name):
        with CaptureQueriesContext(connection) as queries:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        return len(queries)

    def test_pages_do_not_run_more_queries_when_there_are_more_businesses(self):
        names = ["shops:seller_dashboard", "shops:overview", "shops:business_list"]
        self.login("seller1")
        before = {name: self.count_queries(name) for name in names}

        for number in range(6):
            shop = Shop.objects.create(
                owner=self.seller1, name=f"Extra {number}", description="More", is_published=True
            )
            Product.objects.create(
                shop=shop, name=f"Extra product {number}", price=Decimal("100.00"), stock=5, is_published=True
            )
            self.make_order(shop, Order.Status.COMPLETED, "160.00", name=f"Extra buyer {number}")

        after = {name: self.count_queries(name) for name in names}
        for name in names:
            with self.subTest(page=name):
                self.assertLessEqual(after[name], before[name] + 2, f"{name}: {before[name]} -> {after[name]}")