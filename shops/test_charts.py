from datetime import timedelta

from django.contrib.staticfiles import finders
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from orders.models import Order
from orders.tests import PASSWORD

from .charts import business_revenue, daily_sales, status_breakdown
from .dashboard import business_rows
from .models import Shop
from .test_businesses import BusinessTestBase


class DailySalesTests(BusinessTestBase):
    def test_a_business_without_sales_gets_thirty_zero_filled_days(self):
        data = daily_sales([self.shop3.pk])
        self.assertEqual(len(data["labels"]), 30)
        self.assertEqual(sum(data["revenue"]), 0)
        self.assertEqual(sum(data["orders"]), 0)
        self.assertEqual(data["labels"][-1], timezone.localdate().strftime("%d %b"))

    def test_only_accepted_orders_of_the_right_shop_and_period_are_counted(self):
        self.make_order(self.shop1, Order.Status.COMPLETED, "510.00")

        three_days_ago = self.make_order(self.shop1, Order.Status.CONFIRMED, "200.00")
        Order.objects.filter(pk=three_days_ago.pk).update(created_at=timezone.now() - timedelta(days=3))

        ancient = self.make_order(self.shop1, Order.Status.COMPLETED, "777.00")
        Order.objects.filter(pk=ancient.pk).update(created_at=timezone.now() - timedelta(days=40))

        self.make_order(self.shop1, Order.Status.PENDING, "300.00")
        self.make_order(self.shop1, Order.Status.REJECTED, "1000.00")
        self.make_order(self.shop2, Order.Status.COMPLETED, "999.00")

        data = daily_sales([self.shop1.pk])
        self.assertEqual(data["revenue"][-1], 510.0)
        self.assertEqual(data["orders"][-1], 1)
        self.assertEqual(data["revenue"][-4], 200.0)
        self.assertEqual(sum(data["revenue"]), 710.0)
        self.assertEqual(sum(data["orders"]), 2)

    def test_several_shops_are_added_together(self):
        self.make_order(self.shop1, Order.Status.COMPLETED, "510.00")
        self.make_order(self.shop3, Order.Status.COMPLETED, "200.00")
        data = daily_sales([self.shop1.pk, self.shop3.pk])
        self.assertEqual(data["revenue"][-1], 710.0)
        self.assertEqual(data["orders"][-1], 2)

    def test_the_number_of_days_can_be_chosen(self):
        self.assertEqual(len(daily_sales([self.shop1.pk], days=7)["labels"]), 7)


class StatusAndBusinessChartTests(BusinessTestBase):
    def test_status_breakdown_counts_each_status_of_the_given_shops_only(self):
        self.make_order(self.shop1, Order.Status.PENDING, "100.00")
        self.make_order(self.shop1, Order.Status.PENDING, "100.00")
        self.make_order(self.shop1, Order.Status.COMPLETED, "100.00")
        self.make_order(self.shop2, Order.Status.CANCELLED, "100.00")

        data = status_breakdown([self.shop1.pk])
        counts = dict(zip(data["labels"], data["values"]))
        self.assertEqual(
            counts, {Order.Status.PENDING.label: 2, Order.Status.COMPLETED.label: 1}
        )
        self.assertEqual(len(data["colors"]), 2)

    def test_status_breakdown_of_a_shop_without_orders_is_empty(self):
        self.assertEqual(status_breakdown([self.shop3.pk]), {"labels": [], "values": [], "colors": []})

    def test_revenue_by_business(self):
        self.make_order(self.shop1, Order.Status.COMPLETED, "510.00")
        self.make_order(self.shop3, Order.Status.CONFIRMED, "200.00")
        data = business_revenue(business_rows(self.seller1))
        self.assertEqual(
            dict(zip(data["labels"], data["values"])),
            {"Rahim Fashion": 510.0, "Rahim Electronics": 200.0},
        )


class ChartPageTests(BusinessTestBase):
    def test_the_dashboard_has_the_chart_data_the_scripts_and_the_counters(self):
        self.make_order(self.shop1, Order.Status.COMPLETED, "510.00")
        self.login("seller1")
        response = self.client.get(reverse("shops:seller_dashboard"))
        self.assertContains(response, 'id="chart-data"')
        self.assertContains(response, "chart.umd.js")
        self.assertContains(response, "integrity=")
        self.assertContains(response, "js/charts.js")
        self.assertContains(response, "data-counter")
        daily = response.context["charts"]["daily"]
        self.assertEqual(len(daily["labels"]), 30)
        self.assertEqual(daily["revenue"][-1], 510.0)

    def test_a_seller_without_a_business_gets_no_charts(self):
        User.objects.create_user(username="newbie", password=PASSWORD, role="seller")
        self.client.login(username="newbie", password=PASSWORD)
        response = self.client.get(reverse("shops:seller_dashboard"))
        self.assertIsNone(response.context["charts"])
        self.assertNotContains(response, "chart.umd.js")

    def test_the_overview_charts_cover_only_own_businesses(self):
        self.make_order(self.shop1, Order.Status.COMPLETED, "510.00")
        self.make_order(self.shop2, Order.Status.COMPLETED, "999.00")
        self.login("seller1")
        response = self.client.get(reverse("shops:overview"))
        charts = response.context["charts"]
        self.assertEqual(set(charts["businesses"]["labels"]), {"Rahim Fashion", "Rahim Electronics"})
        self.assertEqual(charts["daily"]["revenue"][-1], 510.0)
        self.assertNotContains(response, "Karim Books")
        self.assertNotContains(response, "999.00")

    def test_business_names_cannot_break_out_of_the_chart_data(self):
        Shop.objects.filter(pk=self.shop3.pk).update(name="</script><b>x")
        self.login("seller1")
        response = self.client.get(reverse("shops:overview"))
        self.assertNotContains(response, "</script><b>x")
        self.assertNotContains(response, "<b>x")

    def test_chart_library_is_loaded_only_where_charts_exist(self):
        self.login("seller1")
        for name in [
            "catalog:product_list",
            "orders:seller_order_list",
            "reports:sales_report",
            "shops:business_list",
            "accounts:account_settings",
        ]:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertContains(response, "css/marketflow.css")
                self.assertContains(response, "css/seller.css")
                self.assertContains(response, "js/marketflow.js")
                self.assertNotContains(response, "chart.umd.js")

    def test_customer_pages_do_not_load_the_seller_stylesheet(self):
        response = self.client.get(reverse("marketplace:home"))
        self.assertNotContains(response, "css/seller.css")

    def test_the_static_files_are_found(self):
        for path in ["css/marketflow.css", "css/seller.css", "js/marketflow.js", "js/charts.js"]:
            with self.subTest(file=path):
                self.assertIsNotNone(finders.find(path))