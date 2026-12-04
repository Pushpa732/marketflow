import csv
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from orders.models import Order, OrderItem
from orders.test_seller_orders import SellerOrderTestBase
from payments.models import Payment

from .services import build_report, month_periods


class ReportTestBase(SellerOrderTestBase):
    def setUp(self):
        super().setUp()
        Order.objects.all().delete()  # every test starts without orders
        self.sales_url = reverse("reports:sales_report")

    def at(self, year, month, day, hour=12, minute=0):
        return timezone.make_aware(datetime(year, month, day, hour, minute))

    def today_noon(self):
        today = timezone.localdate()
        return self.at(today.year, today.month, today.day)

    def order_on(self, when, shop=None, status=Order.Status.COMPLETED, quantity=1,
                 payment_status=None, customer=None):
        order = self.make_order(shop or self.shop1, customer=customer, status=status)
        Order.objects.filter(pk=order.pk).update(created_at=when)
        if quantity != 1:
            OrderItem.objects.filter(order=order).update(quantity=quantity)
        if payment_status:
            Payment.objects.filter(order=order).update(status=payment_status)
        return order

    def day_row(self, day, shop=None):
        return build_report(shop or self.shop1, day, day)["rows"][0]


class SalesRuleTests(ReportTestBase):
    def test_only_accepted_orders_count_as_sales(self):
        for status in Order.Status.values:
            self.order_on(self.at(2026, 12, 5), status=status)
        row = self.day_row(date(2026, 12, 5))
        self.assertEqual((row["placed"], row["accepted"], row["completed"], row["lost"]), (7, 4, 1, 2))
        self.assertEqual(row["sales"], Decimal("2040.00"))
        self.assertEqual(row["items_revenue"], Decimal("1800.00"))
        self.assertEqual(row["delivery"], Decimal("240.00"))

    def test_another_shops_orders_are_excluded(self):
        self.order_on(self.at(2026, 12, 5))
        self.order_on(self.at(2026, 12, 5), shop=self.shop2, customer=self.other_customer)
        self.assertEqual(self.day_row(date(2026, 12, 5))["placed"], 1)

    def test_empty_days_are_listed_with_zeros(self):
        self.order_on(self.at(2026, 12, 5))
        rows = build_report(self.shop1, date(2026, 12, 1), date(2026, 12, 7))["rows"]
        self.assertEqual([r["period"] for r in rows], [date(2026, 12, d) for d in range(1, 8)])
        self.assertEqual([r["placed"] for r in rows], [0, 0, 0, 0, 1, 0, 0])

    def test_orders_are_grouped_by_the_bangladesh_date(self):
        self.order_on(self.at(2026, 12, 5, 23, 30))
        self.order_on(self.at(2026, 12, 6, 0, 30))
        rows = build_report(self.shop1, date(2026, 12, 5), date(2026, 12, 6))["rows"]
        self.assertEqual([r["placed"] for r in rows], [1, 1])

    def test_the_period_includes_its_first_and_last_day_only(self):
        for when in [self.at(2026, 11, 30, 23, 59), self.at(2026, 12, 1, 0, 0),
                     self.at(2026, 12, 7, 23, 59), self.at(2026, 12, 8, 0, 0)]:
            self.order_on(when)
        report = build_report(self.shop1, date(2026, 12, 1), date(2026, 12, 7))
        self.assertEqual(report["totals"]["placed"], 2)

    def test_units_count_only_accepted_orders(self):
        self.order_on(self.at(2026, 12, 5), status=Order.Status.COMPLETED, quantity=3)
        self.order_on(self.at(2026, 12, 5), status=Order.Status.SHIPPED, quantity=2)
        self.order_on(self.at(2026, 12, 5), status=Order.Status.PENDING, quantity=5)
        self.assertEqual(self.day_row(date(2026, 12, 5))["units"], 5)

    def test_paid_and_unpaid_amounts(self):
        day = self.at(2026, 12, 5)
        self.order_on(day, status=Order.Status.COMPLETED, payment_status=Payment.Status.PAID)
        self.order_on(day, status=Order.Status.CONFIRMED)
        self.order_on(day, status=Order.Status.SHIPPED, payment_status=Payment.Status.REFUNDED)
        row = self.day_row(date(2026, 12, 5))
        self.assertEqual(row["sales"], Decimal("1530.00"))
        self.assertEqual(row["paid"], Decimal("510.00"))
        self.assertEqual(row["unpaid"], Decimal("1020.00"))

    def test_average_order_value(self):
        self.order_on(self.at(2026, 12, 5))
        self.order_on(self.at(2026, 12, 5))
        self.assertEqual(self.day_row(date(2026, 12, 5))["average"], Decimal("510.00"))
        self.assertEqual(self.day_row(date(2026, 12, 6))["average"], Decimal("0.00"))

    def test_totals_are_the_sum_of_the_rows(self):
        self.order_on(self.at(2026, 12, 5))
        self.order_on(self.at(2026, 12, 6))
        report = build_report(self.shop1, date(2026, 12, 4), date(2026, 12, 7))
        self.assertEqual(report["totals"]["sales"], sum(r["sales"] for r in report["rows"]))
        self.assertEqual(report["totals"]["sales"], Decimal("1020.00"))

    def test_bars_are_relative_to_the_best_day(self):
        self.order_on(self.at(2026, 12, 5))
        self.order_on(self.at(2026, 12, 5))
        self.order_on(self.at(2026, 12, 6))
        rows = build_report(self.shop1, date(2026, 12, 5), date(2026, 12, 6))["rows"]
        self.assertEqual([r["bar"] for r in rows], [100, 50])

    def test_monthly_report_groups_by_month_and_lists_empty_months(self):
        self.order_on(self.at(2026, 10, 15))
        self.order_on(self.at(2026, 12, 5))
        self.order_on(self.at(2026, 12, 20))
        report = build_report(self.shop1, date(2026, 10, 1), date(2026, 12, 31), "month")
        self.assertEqual([r["period"] for r in report["rows"]],
                         [date(2026, 10, 1), date(2026, 11, 1), date(2026, 12, 1)])
        self.assertEqual([r["accepted"] for r in report["rows"]], [1, 0, 2])

    def test_month_periods(self):
        self.assertEqual(
            month_periods(date(2026, 3, 15), date(2026, 6, 2)),
            [date(2026, 3, 1), date(2026, 4, 1), date(2026, 5, 1), date(2026, 6, 1)],
        )
        self.assertEqual(
            month_periods(date(2026, 11, 5), date(2027, 1, 5)),
            [date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1)],
        )


class SalesPageTests(ReportTestBase):
    def test_visitor_customer_and_shopless_seller_are_handled(self):
        response = self.client.get(self.sales_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

        self.login("cust")
        self.assertEqual(self.client.get(self.sales_url).status_code, 403)

        self.client.logout()
        User.objects.create_user(username="newseller", password="StrongPass#2026", role="seller")
        self.login("newseller")
        self.assertRedirects(self.client.get(self.sales_url), reverse("shops:shop_profile"))

    def test_seller_sees_only_their_own_numbers(self):
        self.shop2.delivery_charge = Decimal("100.00")
        self.shop2.save()
        self.order_on(self.today_noon())
        self.order_on(self.today_noon(), shop=self.shop2)  # total 550.00
        self.login("seller1")
        response = self.client.get(self.sales_url)
        self.assertEqual(response.context["report"]["totals"]["sales"], Decimal("510.00"))
        self.assertNotContains(response, "550.00")

    def test_default_period_is_the_last_30_days(self):
        self.order_on(self.today_noon())
        self.order_on(self.today_noon() - timedelta(days=40))
        self.login("seller1")
        report = self.client.get(self.sales_url).context["report"]
        self.assertEqual(len(report["rows"]), 30)
        self.assertEqual(report["totals"]["placed"], 1)

    def test_a_chosen_period_is_used(self):
        self.order_on(self.at(2026, 12, 5))
        self.login("seller1")
        response = self.client.get(self.sales_url, {"start": "2026-12-01", "end": "2026-12-07"})
        self.assertEqual(len(response.context["report"]["rows"]), 7)
        self.assertEqual(response.context["report"]["totals"]["placed"], 1)

    def test_start_only_and_end_only(self):
        self.login("seller1")
        today = timezone.localdate()
        only_start = self.client.get(self.sales_url, {"start": (today - timedelta(days=9)).isoformat()})
        self.assertEqual(len(only_start.context["report"]["rows"]), 10)
        only_end = self.client.get(self.sales_url, {"end": "2026-12-31"})
        self.assertEqual(only_end.context["report"]["start"], date(2026, 12, 2))

    def test_wrong_dates_show_an_error_and_use_the_default_period(self):
        self.login("seller1")
        for params, text in [
            ({"start": "not-a-date"}, "valid date"),
            ({"start": "2026-12-10", "end": "2026-12-01"}, "must not be after"),
            ({"start": "2024-01-01", "end": "2026-12-01"}, "at most 366 days"),
        ]:
            with self.subTest(params=params):
                response = self.client.get(self.sales_url, params)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, text)
                self.assertEqual(len(response.context["report"]["rows"]), 30)

    def test_monthly_view_shows_twelve_months(self):
        self.login("seller1")
        report = self.client.get(self.sales_url, {"view": "monthly"}).context["report"]
        self.assertEqual(len(report["rows"]), 12)
        self.assertEqual(report["rows"][-1]["period"], timezone.localdate().replace(day=1))

    def test_unknown_view_falls_back_to_daily(self):
        self.login("seller1")
        response = self.client.get(self.sales_url, {"view": "hacker"})
        self.assertEqual(response.context["view"], "daily")

    def test_today_and_month_cards(self):
        self.order_on(self.today_noon())
        self.login("seller1")
        response = self.client.get(self.sales_url)
        self.assertEqual(response.context["today_totals"]["sales"], Decimal("510.00"))
        self.assertEqual(response.context["month_totals"]["accepted"], 1)


class CsvExportTests(ReportTestBase):
    def export(self, **params):
        params = {"export": "csv", **params}
        return self.client.get(self.sales_url, params)

    def test_the_csv_contains_the_rows_and_a_total_line(self):
        self.order_on(self.at(2026, 12, 5))
        self.login("seller1")
        response = self.export(start="2026-12-04", end="2026-12-06")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertIn("sales_daily_2026-12-04_2026-12-06.csv", response["Content-Disposition"])
        lines = list(csv.reader(response.content.decode("utf-8-sig").splitlines()))
        self.assertEqual(lines[0][0], "Period")
        self.assertEqual(lines[2][0], "2026-12-05")
        self.assertEqual(lines[2][6], "510.00")
        self.assertEqual(lines[-1][0], "Total")
        self.assertEqual(len(lines), 1 + 3 + 1)

    def test_the_csv_never_contains_another_shops_data(self):
        self.shop2.delivery_charge = Decimal("100.00")
        self.shop2.save()
        self.order_on(self.at(2026, 12, 5), shop=self.shop2)
        self.login("seller1")
        content = self.export(start="2026-12-05", end="2026-12-05").content.decode("utf-8-sig")
        self.assertNotIn("550.00", content)

    def test_the_monthly_csv(self):
        self.login("seller1")
        lines = list(csv.reader(self.export(view="monthly").content.decode("utf-8-sig").splitlines()))
        self.assertEqual(len(lines), 1 + 12 + 1)

    def test_visitor_cannot_download(self):
        self.assertEqual(self.export().status_code, 302)