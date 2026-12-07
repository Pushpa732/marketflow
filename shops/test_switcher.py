from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Product
from orders.models import Order
from orders.tests import PASSWORD

from .dashboard import overview_data
from .helpers import MAX_SHOPS_PER_SELLER
from .models import Shop
from .test_businesses import BusinessTestBase


class SwitcherTests(BusinessTestBase):
    def test_the_dropdown_lists_only_own_businesses(self):
        self.login("seller1")
        response = self.client.get(reverse("shops:seller_dashboard"))
        self.assertEqual(
            {shop.pk for shop in response.context["nav_shops"]}, {self.shop1.pk, self.shop3.pk}
        )
        self.assertContains(response, "Rahim Electronics")
        self.assertContains(response, reverse("shops:business_select", args=[self.shop3.pk]))
        self.assertNotContains(response, "Karim Books")
        self.assertNotContains(response, reverse("shops:business_select", args=[self.shop2.pk]))

    def test_the_top_bar_shows_the_selected_business(self):
        self.login("seller1")
        self.select(self.shop3)
        response = self.client.get(reverse("shops:seller_dashboard"))
        self.assertEqual(response.context["nav_shop"], self.shop3)

    def test_switching_keeps_the_seller_on_the_same_kind_of_page(self):
        self.login("seller1")
        for name in [
            "shops:seller_dashboard",
            "shops:business_list",
            "catalog:product_list",
            "orders:seller_order_list",
            "reports:sales_report",
            "reports:products_report",
            "reports:customers_report",
            "accounts:account_settings",
        ]:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.context["nav_switch_next"], reverse(name))

    def test_detail_and_form_pages_go_to_the_dashboard_after_switching(self):
        self.login("seller1")
        pages = [
            reverse("shops:business_edit", args=[self.shop1.pk]),
            reverse("shops:business_create"),
            reverse("shops:overview"),
        ]
        for url in pages:
            with self.subTest(page=url):
                response = self.client.get(url)
                self.assertEqual(response.context["nav_switch_next"], reverse("shops:seller_dashboard"))

    def test_switching_from_the_product_list_shows_the_other_products(self):
        self.login("seller1")
        page = self.client.get(reverse("catalog:product_list"))
        response = self.select(self.shop3, next=page.context["nav_switch_next"])
        self.assertRedirects(response, reverse("catalog:product_list"))
        self.assertContains(self.client.get(reverse("catalog:product_list")), "Phone Charger")

    def test_an_inactive_business_is_labelled(self):
        self.login("seller1")
        self.client.post(reverse("shops:business_deactivate", args=[self.shop3.pk]))
        self.assertContains(self.client.get(reverse("shops:seller_dashboard")), "Inactive")

    def test_the_add_option_disappears_at_the_limit(self):
        self.login("seller1")
        add_url = reverse("shops:business_create")
        self.assertContains(self.client.get(reverse("shops:seller_dashboard")), add_url)

        for number in range(MAX_SHOPS_PER_SELLER - 2):
            Shop.objects.create(owner=self.seller1, name=f"Extra {number}")
        response = self.client.get(reverse("shops:seller_dashboard"))
        self.assertFalse(response.context["nav_can_add"])
        self.assertNotContains(response, add_url)

    def test_a_seller_without_a_business_sees_an_empty_switcher(self):
        User.objects.create_user(username="newbie", password=PASSWORD, role="seller")
        self.client.login(username="newbie", password=PASSWORD)
        response = self.client.get(reverse("shops:seller_dashboard"))
        self.assertEqual(response.context["nav_shops"], [])
        self.assertIsNone(response.context["nav_shop"])
        self.assertContains(response, reverse("shops:business_create"))

    def test_customers_get_no_switcher_data(self):
        self.login("cust")
        response = self.client.get(reverse("marketplace:home"))
        self.assertNotIn("nav_shops", response.context)


class EachBusinessReportsTests(BusinessTestBase):
    def test_the_sales_report_follows_the_selected_business(self):
        self.make_order(self.shop1, Order.Status.COMPLETED, "510.00")
        self.make_order(self.shop3, Order.Status.COMPLETED, "200.00")
        today = timezone.localdate().isoformat()
        params = {"export": "csv", "start": today, "end": today}
        url = reverse("reports:sales_report")
        self.login("seller1")

        self.select(self.shop1)
        content = self.client.get(url, params).content.decode("utf-8-sig")
        self.assertIn("510.00", content)
        self.assertNotIn("200.00", content)

        self.select(self.shop3)
        content = self.client.get(url, params).content.decode("utf-8-sig")
        self.assertIn("200.00", content)
        self.assertNotIn("510.00", content)

    def test_the_inventory_report_follows_the_selected_business(self):
        Product.objects.filter(pk=self.shirt.pk).update(stock=1)
        url = reverse("reports:products_report")
        self.login("seller1")

        self.select(self.shop1)
        low = self.client.get(url).context["low"]
        self.assertEqual([product.name for product in low], ["Blue T-Shirt"])

        self.select(self.shop3)
        self.assertEqual(list(self.client.get(url).context["low"]), [])


class OverviewNumbersTests(BusinessTestBase):
    def setUp(self):
        super().setUp()
        self.make_order(self.shop1, Order.Status.COMPLETED, "510.00")
        self.make_order(self.shop1, Order.Status.PENDING, "300.00")
        self.make_order(self.shop3, Order.Status.CONFIRMED, "200.00", customer=self.other_customer)
        self.make_order(self.shop3, Order.Status.REJECTED, "1000.00")
        self.make_order(self.shop2, Order.Status.COMPLETED, "999.00")  # another seller
        self.data = overview_data(self.seller1)

    def test_totals_combine_all_own_businesses_and_nobody_elses(self):
        data = self.data
        self.assertEqual(data["business_count"], 2)
        self.assertEqual(data["revenue"], Decimal("710.00"))
        self.assertEqual(data["month_revenue"], Decimal("710.00"))
        self.assertEqual(data["orders_total"], 4)
        self.assertEqual(data["pending"], 1)
        self.assertEqual(data["customers_total"], 2)
        self.assertEqual(data["products_total"], 2)
        self.assertEqual(data["products_published"], 2)

    def test_every_business_gets_its_share_of_the_revenue(self):
        shares = {shop.pk: shop.share for shop in self.data["businesses"]}
        self.assertEqual(shares[self.shop1.pk], 72)
        self.assertEqual(shares[self.shop3.pk], 28)

    def test_recent_orders_come_from_all_own_businesses_newest_first(self):
        orders = self.data["recent_orders"]
        self.assertEqual(len(orders), 4)
        self.assertEqual({order.shop_id for order in orders}, {self.shop1.pk, self.shop3.pk})
        self.assertEqual([order.pk for order in orders], sorted((order.pk for order in orders), reverse=True))

    def test_best_sellers_combine_businesses_and_count_accepted_orders_only(self):
        accepted1 = Order.objects.get(shop=self.shop1, status=Order.Status.COMPLETED)
        accepted3 = Order.objects.get(shop=self.shop3, status=Order.Status.CONFIRMED)
        pending1 = Order.objects.get(shop=self.shop1, status=Order.Status.PENDING)
        foreign = Order.objects.get(shop=self.shop2)
        self.add_item(accepted1, self.shirt, 3)
        self.add_item(accepted3, self.gadget, 5)
        self.add_item(pending1, self.shirt, 50)
        self.add_item(foreign, self.novel, 99)

        rows = overview_data(self.seller1)["best_sellers"]
        self.assertEqual(
            [(row["name"], row["shop"], row["units"]) for row in rows],
            [("Phone Charger", "Rahim Electronics", 5), ("Blue T-Shirt", "Rahim Fashion", 3)],
        )

    def test_low_stock_products_of_all_own_businesses(self):
        Product.objects.filter(pk=self.shirt.pk).update(stock=1)
        data = overview_data(self.seller1)
        self.assertEqual(data["low_stock_total"], 1)
        self.assertEqual(
            [(product.name, product.shop.name) for product in data["low_stock"]],
            [("Blue T-Shirt", "Rahim Fashion")],
        )

    def test_a_seller_without_businesses_gets_zeros(self):
        newbie = User.objects.create_user(username="newbie", password=PASSWORD, role="seller")
        data = overview_data(newbie)
        self.assertEqual(data["business_count"], 0)
        self.assertEqual(data["revenue"], Decimal("0.00"))
        self.assertEqual((data["recent_orders"], data["best_sellers"], data["low_stock"]), ([], [], []))


class OverviewPageTests(BusinessTestBase):
    def setUp(self):
        super().setUp()
        self.url = reverse("shops:overview")
        self.make_order(self.shop1, Order.Status.COMPLETED, "510.00")
        self.make_order(self.shop3, Order.Status.CONFIRMED, "200.00")
        self.make_order(self.shop2, Order.Status.COMPLETED, "999.00")

    def test_the_page_shows_all_own_businesses_and_nobody_elses(self):
        self.login("seller1")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "shops/overview.html")
        self.assertTemplateUsed(response, "seller/base_seller.html")
        for text in ["Rahim Fashion", "Rahim Electronics", "710.00"]:
            self.assertContains(response, text)
        self.assertNotContains(response, "Karim Books")
        self.assertNotContains(response, "999.00")

    def test_opening_an_order_switches_to_its_business_first(self):
        order = Order.objects.get(shop=self.shop3)
        detail = reverse("orders:seller_order_detail", args=[order.order_number])
        self.login("seller1")
        page = self.client.get(self.url)
        self.assertContains(page, reverse("shops:business_select", args=[self.shop3.pk]))
        self.assertContains(page, detail)

        response = self.select(self.shop3, next=detail)
        self.assertRedirects(response, detail, fetch_redirect_response=False)
        self.assertEqual(self.client.get(detail).status_code, 200)

    def test_viewing_the_overview_does_not_change_the_selected_business(self):
        self.login("seller1")
        self.select(self.shop3)
        self.client.get(self.url)
        self.assertEqual(self.dashboard_shop(), self.shop3)

    def test_an_inactive_business_is_still_counted_but_labelled(self):
        self.login("seller1")
        self.client.post(reverse("shops:business_deactivate", args=[self.shop3.pk]))
        response = self.client.get(self.url)
        self.assertContains(response, "710.00")
        self.assertContains(response, "Inactive")

    def test_a_seller_without_a_business_is_invited_to_create_one(self):
        User.objects.create_user(username="newbie", password=PASSWORD, role="seller")
        self.client.login(username="newbie", password=PASSWORD)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Create your first business")

    def test_customers_are_refused_and_visitors_sent_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)
        self.login("cust")
        self.assertEqual(self.client.get(self.url).status_code, 403)