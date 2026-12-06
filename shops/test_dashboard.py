from decimal import Decimal

from django.urls import reverse

from accounts.models import User
from catalog.models import Product
from orders.models import Order, OrderItem
from orders.tests import PASSWORD, CheckoutTestBase

from .dashboard import dashboard_data


class DashboardTestBase(CheckoutTestBase):
    def make_order(self, shop, status, total, customer=None, name="Buyer"):
        total = Decimal(total)
        return Order.objects.create(
            customer=customer or self.customer,
            shop=shop,
            status=status,
            subtotal=total - Decimal("60.00"),
            delivery_charge=Decimal("60.00"),
            total=total,
            shipping_name=name,
            shipping_phone="01712345678",
            shipping_address="House 1",
            shipping_city="Dhaka",
        )

    def add_item(self, order, product, quantity):
        return OrderItem.objects.create(
            order=order,
            product=product,
            product_name=product.name,
            unit_price=product.price,
            quantity=quantity,
        )


class DashboardNumbersTests(DashboardTestBase):
    def test_only_accepted_orders_count_as_revenue(self):
        self.make_order(self.shop1, Order.Status.CONFIRMED, "510.00")
        self.make_order(self.shop1, Order.Status.COMPLETED, "700.00", customer=self.other_customer)
        self.make_order(self.shop1, Order.Status.PENDING, "300.00")
        self.make_order(self.shop1, Order.Status.REJECTED, "1000.00")

        stats = dashboard_data(self.shop1)
        self.assertEqual(stats["revenue"], Decimal("1210.00"))
        self.assertEqual(stats["month_revenue"], Decimal("1210.00"))
        self.assertEqual(stats["orders_total"], 4)
        self.assertEqual(stats["pending"], 1)
        self.assertEqual(stats["customers_total"], 2)

    def test_a_shop_without_orders_has_zero_numbers(self):
        stats = dashboard_data(self.shop2)
        self.assertEqual(stats["revenue"], Decimal("0.00"))
        self.assertEqual(stats["orders_total"], 0)
        self.assertEqual(stats["customers_total"], 0)
        self.assertEqual(stats["recent_orders"], [])
        self.assertEqual(stats["best_sellers"], [])
        self.assertEqual(stats["products_total"], 1)

    def test_other_shops_are_never_counted(self):
        self.make_order(self.shop1, Order.Status.COMPLETED, "510.00")
        self.make_order(self.shop2, Order.Status.COMPLETED, "999.00")
        self.assertEqual(dashboard_data(self.shop1)["revenue"], Decimal("510.00"))
        self.assertEqual(dashboard_data(self.shop2)["revenue"], Decimal("999.00"))

    def test_the_five_newest_orders_come_first(self):
        orders = [self.make_order(self.shop1, Order.Status.PENDING, "510.00") for _ in range(7)]
        recent = dashboard_data(self.shop1)["recent_orders"]
        expected = sorted((order.pk for order in orders), reverse=True)[:5]
        self.assertEqual([order.pk for order in recent], expected)

    def test_best_sellers_count_accepted_orders_only(self):
        accepted = self.make_order(self.shop1, Order.Status.COMPLETED, "510.00")
        pending = self.make_order(self.shop1, Order.Status.PENDING, "510.00")
        self.add_item(accepted, self.shirt, 3)
        self.add_item(pending, self.shirt, 50)
        rows = dashboard_data(self.shop1)["best_sellers"]
        self.assertEqual([(row["name"], row["units"]) for row in rows], [("Blue T-Shirt", 3)])

    def test_low_stock_products_are_listed(self):
        Product.objects.filter(pk=self.shirt.pk).update(stock=1)
        stats = dashboard_data(self.shop1)
        self.assertEqual(stats["low_stock_total"], 1)
        self.assertEqual([product.name for product in stats["low_stock"]], ["Blue T-Shirt"])


class DashboardPageTests(DashboardTestBase):
    def setUp(self):
        super().setUp()
        self.url = reverse("shops:seller_dashboard")

    def test_the_dashboard_uses_the_seller_layout_and_shows_only_own_data(self):
        self.make_order(self.shop1, Order.Status.COMPLETED, "510.00", name="Own Buyer")
        self.make_order(self.shop2, Order.Status.COMPLETED, "999.00", name="Karim Buyer")
        self.login("seller1")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "seller/base_seller.html")
        self.assertContains(response, "Rahim Fashion")
        self.assertContains(response, "Own Buyer")
        self.assertContains(response, "510.00")
        self.assertNotContains(response, "Karim Books")
        self.assertNotContains(response, "Karim Buyer")
        self.assertNotContains(response, "999.00")

    def test_the_alerts_appear_and_disappear(self):
        order = self.make_order(self.shop1, Order.Status.PENDING, "510.00")
        self.login("seller1")
        self.assertContains(self.client.get(self.url), "waiting for your attention")
        Order.objects.filter(pk=order.pk).update(status=Order.Status.CONFIRMED)
        self.assertNotContains(self.client.get(self.url), "waiting for your attention")

        Product.objects.filter(pk=self.shirt.pk).update(stock=0)
        self.assertContains(self.client.get(self.url), "low on stock")

    def test_a_seller_without_a_shop_is_asked_to_create_one(self):
        User.objects.create_user(username="newbie", password=PASSWORD, role="seller")
        self.client.login(username="newbie", password=PASSWORD)
        response = self.client.get(self.url)
        self.assertIsNone(response.context["shop"])
        self.assertContains(response, "Create your shop")

    def test_the_sidebar_links_and_the_pending_badge(self):
        self.make_order(self.shop1, Order.Status.PENDING, "510.00")
        self.login("seller1")
        response = self.client.get(self.url)
        for name in [
            "catalog:product_list",
            "orders:seller_order_list",
            "reports:sales_report",
            "shops:shop_profile",
            "accounts:account_settings",
        ]:
            with self.subTest(link=name):
                self.assertContains(response, reverse(name))
        self.assertEqual(response.context["nav_pending"], 1)

    def test_every_seller_page_uses_the_seller_layout(self):
        self.login("seller1")
        for name in [
            "shops:seller_dashboard",
            "shops:shop_profile",
            "catalog:product_list",
            "catalog:product_create",
            "orders:seller_order_list",
            "reports:sales_report",
            "reports:products_report",
            "reports:customers_report",
            "accounts:account_settings",
        ]:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, "seller/base_seller.html")

    def test_public_pages_keep_the_customer_layout_even_for_a_seller(self):
        self.login("seller1")
        response = self.client.get(reverse("marketplace:home"))
        self.assertTemplateUsed(response, "base.html")
        self.assertTemplateNotUsed(response, "seller/base_seller.html")

    def test_customers_never_get_the_seller_layout_or_sidebar_data(self):
        self.login("cust")
        response = self.client.get(reverse("marketplace:home"))
        self.assertTemplateNotUsed(response, "seller/base_seller.html")
        self.assertNotIn("nav_shop", response.context)
        self.assertEqual(self.client.get(self.url).status_code, 403)