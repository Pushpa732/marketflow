from datetime import timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Product
from orders.models import Order, OrderItem

from .services import best_sellers, customer_rows, low_stock_products
from .tests import ReportTestBase


class InsightTestBase(ReportTestBase):
    def setUp(self):
        super().setUp()
        self.cap = Product.objects.create(
            shop=self.shop1, name="Cotton Cap", price=Decimal("200.00"), stock=20, is_published=True
        )

    def order_with(self, items, status=Order.Status.COMPLETED, shop=None, customer=None, when=None):
        order = self.order_on(when or timezone.now(), shop=shop, status=status, customer=customer)
        order.items.all().delete()
        for product, quantity in items:
            OrderItem.objects.create(
                order=order, product=product, product_name=product.name,
                unit_price=product.price, quantity=quantity,
            )
        return order


class BestSellerTests(InsightTestBase):
    def test_products_are_ranked_by_units_sold(self):
        self.order_with([(self.shirt, 3), (self.cap, 1)])
        self.order_with([(self.shirt, 2)])
        rows = best_sellers(self.shop1)
        self.assertEqual([(r["name"], r["units"]) for r in rows], [("Blue T-Shirt", 5), ("Cotton Cap", 1)])
        self.assertEqual(rows[0]["revenue"], Decimal("2250.00"))
        self.assertEqual((rows[0]["rank"], rows[0]["bar"], rows[1]["bar"]), (1, 100, 20))

    def test_only_accepted_orders_count(self):
        self.order_with([(self.shirt, 9)], status=Order.Status.PENDING)
        self.order_with([(self.shirt, 9)], status=Order.Status.CANCELLED)
        self.order_with([(self.cap, 1)])
        self.assertEqual([r["name"] for r in best_sellers(self.shop1)], ["Cotton Cap"])

    def test_the_time_window(self):
        self.order_with([(self.shirt, 2)], when=timezone.now() - timedelta(days=40))
        self.assertEqual(best_sellers(self.shop1, days=30), [])
        self.assertEqual(len(best_sellers(self.shop1, days=90)), 1)

    def test_a_renamed_product_appears_once_with_its_current_name(self):
        self.order_with([(self.shirt, 1)])
        self.shirt.name = "Renamed Shirt"
        self.shirt.save()
        self.order_with([(self.shirt, 1)])
        rows = best_sellers(self.shop1)
        self.assertEqual([(r["name"], r["units"]) for r in rows], [("Renamed Shirt", 2)])

    def test_a_deleted_product_is_still_listed(self):
        self.order_with([(self.cap, 2)])
        self.cap.delete()
        rows = best_sellers(self.shop1)
        self.assertEqual((rows[0]["name"], rows[0]["deleted"], rows[0]["units"]), ("Cotton Cap", True, 2))

    def test_another_shops_sales_are_excluded(self):
        self.order_with([(self.novel, 4)], shop=self.shop2)
        self.assertEqual(best_sellers(self.shop1), [])

    def test_equal_units_are_ranked_by_revenue(self):
        self.order_with([(self.cap, 1), (self.shirt, 1)])
        self.assertEqual([r["name"] for r in best_sellers(self.shop1)], ["Blue T-Shirt", "Cotton Cap"])

    def test_only_ten_products_are_listed(self):
        for number in range(12):
            product = Product.objects.create(
                shop=self.shop1, name=f"Item {number:02d}", price=Decimal("10.00"), stock=5, is_published=True
            )
            self.order_with([(product, 1)])
        self.assertEqual(len(best_sellers(self.shop1)), 10)


class LowStockTests(InsightTestBase):
    def test_products_at_or_below_their_alert_level_are_listed_lowest_first(self):
        Product.objects.filter(pk=self.shirt.pk).update(stock=5, low_stock_threshold=5)
        Product.objects.filter(pk=self.cap.pk).update(stock=0, low_stock_threshold=5, is_published=False)
        extra = Product.objects.create(shop=self.shop1, name="Fine", price=Decimal("1.00"), stock=6, low_stock_threshold=5)
        names = [p.name for p in low_stock_products(self.shop1)]
        self.assertEqual(names, ["Cotton Cap", "Blue T-Shirt"])  # drafts included, "Fine" excluded
        self.assertNotIn(extra.name, names)

    def test_another_shops_products_are_excluded(self):
        Product.objects.filter(pk=self.novel.pk).update(stock=0)
        self.assertEqual(list(low_stock_products(self.shop1)), [])

    def test_recent_sales_are_shown_next_to_each_low_product(self):
        Product.objects.filter(pk=self.shirt.pk).update(stock=1)
        self.order_with([(self.shirt, 3)])
        self.order_with([(self.shirt, 4)], status=Order.Status.PENDING)
        self.order_with([(self.shirt, 2)], when=timezone.now() - timedelta(days=40))
        low = list(low_stock_products(self.shop1))
        self.assertEqual(low[0].sold_recently, 3)

    def test_the_shop_counts_its_low_products(self):
        self.assertEqual(self.shop1.low_stock_count, 0)
        Product.objects.filter(pk=self.shirt.pk).update(stock=0)
        self.assertEqual(self.shop1.low_stock_count, 1)


class CustomerReportTests(InsightTestBase):
    def test_orders_and_spending_per_customer(self):
        self.order_with([(self.shirt, 1)])
        self.order_with([(self.shirt, 1)], status=Order.Status.CONFIRMED)
        self.order_with([(self.shirt, 1)], status=Order.Status.CANCELLED)
        row = customer_rows(self.shop1)[0]
        self.assertEqual((row["orders_count"], row["accepted_count"]), (3, 2))
        self.assertEqual(row["spent"], Decimal("1020.00"))
        self.assertTrue(row["returning"])

    def test_the_most_recent_name_and_phone_are_shown(self):
        old = self.order_with([(self.shirt, 1)], when=timezone.now() - timedelta(days=5))
        Order.objects.filter(pk=old.pk).update(shipping_name="Old Name")
        new = self.order_with([(self.shirt, 1)])
        Order.objects.filter(pk=new.pk).update(shipping_name="New Name", shipping_phone="01999999999")
        row = customer_rows(self.shop1)[0]
        self.assertEqual((row["name"], row["phone"]), ("New Name", "01999999999"))

    def test_searching_keeps_all_orders_of_the_matching_customer(self):
        old = self.order_with([(self.shirt, 1)], when=timezone.now() - timedelta(days=5))
        Order.objects.filter(pk=old.pk).update(shipping_name="Old Name")
        self.order_with([(self.shirt, 1)])
        rows = customer_rows(self.shop1, "Old")
        self.assertEqual((len(rows), rows[0]["orders_count"]), (1, 2))
        self.assertEqual(customer_rows(self.shop1, "nobody"), [])

    def test_the_biggest_spender_comes_first(self):
        self.order_with([(self.shirt, 1)], customer=self.other_customer)
        self.order_with([(self.shirt, 1)])
        self.order_with([(self.shirt, 1)])
        self.assertEqual(customer_rows(self.shop1)[0]["customer_id"], self.customer.pk)

    def test_another_shops_customers_are_excluded(self):
        self.order_with([(self.novel, 1)], shop=self.shop2, customer=self.other_customer)
        self.assertEqual(customer_rows(self.shop1), [])


class InsightPageTests(InsightTestBase):
    PAGES = ["reports:products_report", "reports:customers_report"]

    def test_access_rules_for_every_report_page(self):
        for name in ["reports:sales_report", *self.PAGES]:
            with self.subTest(name=name):
                self.client.logout()
                self.assertEqual(self.client.get(reverse(name)).status_code, 302)
                self.login("cust")
                self.assertEqual(self.client.get(reverse(name)).status_code, 403)

    def test_products_page_shows_best_sellers_and_low_stock(self):
        self.order_with([(self.shirt, 2)])
        Product.objects.filter(pk=self.cap.pk).update(stock=0)
        self.login("seller1")
        page = self.client.get(reverse("reports:products_report"))
        self.assertContains(page, "Blue T-Shirt")
        self.assertContains(page, "Cotton Cap")
        self.assertContains(page, "Out of stock")

    def test_the_days_choice_is_validated(self):
        self.login("seller1")
        url = reverse("reports:products_report")
        self.assertEqual(self.client.get(url, {"days": "90"}).context["days"], 90)
        self.assertEqual(self.client.get(url, {"days": "abc"}).context["days"], 30)
        self.assertEqual(self.client.get(url, {"days": "5"}).context["days"], 30)

    def test_customers_page_lists_customers_and_links_to_their_orders(self):
        self.order_with([(self.shirt, 1)])
        self.login("seller1")
        page = self.client.get(reverse("reports:customers_report"))
        self.assertContains(page, "Karim Uddin")
        self.assertContains(page, f"?customer={self.customer.pk}")

    def test_customers_are_paged(self):
        for number in range(25):
            buyer = User.objects.create_user(username=f"buyer{number}", password="x", role="customer")
            self.order_with([(self.shirt, 1)], customer=buyer)
        self.login("seller1")
        response = self.client.get(reverse("reports:customers_report"))
        self.assertEqual(len(response.context["page_obj"]), 20)
        self.assertEqual(response.context["total"], 25)

    def test_the_order_list_can_be_filtered_by_customer(self):
        mine = self.order_with([(self.shirt, 1)])
        theirs = self.order_with([(self.shirt, 1)], customer=self.other_customer)
        Order.objects.filter(pk=theirs.pk).update(shipping_name="Other Buyer")
        self.login("seller1")
        url = reverse("orders:seller_order_list")
        response = self.client.get(url, {"customer": self.customer.pk})
        self.assertContains(response, mine.order_number)
        self.assertNotContains(response, "Other Buyer")
        ignored = self.client.get(url, {"customer": "abc"})
        self.assertContains(ignored, "Other Buyer")

    def test_dashboard_shows_the_low_stock_alert_and_navbar_the_reports_link(self):
        Product.objects.filter(pk=self.shirt.pk).update(stock=0)
        self.login("seller1")
        dashboard = self.client.get(reverse("shops:seller_dashboard"))
        self.assertContains(dashboard, "low on stock")
        self.assertContains(dashboard, reverse("reports:sales_report"))