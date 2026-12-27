from datetime import date, datetime
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from delivery.models import Delivery
from orders.models import Order
from orders.tests import PASSWORD, CheckoutTestBase
from payments.models import Payment

from . import services
from .engine import commission_on, generate_statements, next_month
from .models import CommissionPayment, CommissionRate, Statement, StatementLine


def at(y, m, d, hour=12):
    return timezone.make_aware(datetime(y, m, d, hour))


class Base(CheckoutTestBase):
    TODAY = date(2026, 4, 15)

    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_user(username="boss", password=PASSWORD, role="admin")
        self.seller = self.shop1.owner

    def rate(self, percent, start=date(2026, 1, 1), seller=None):
        return CommissionRate.objects.create(
            seller=seller, percent=Decimal(percent), effective_from=start, created_by_name="boss"
        )

    def sale(self, subtotal, completed, paid=None, shop=None):
        """A completed and paid order. completed and paid are (month, day) in 2026."""
        subtotal = Decimal(subtotal)
        order = Order.objects.create(
            customer=self.customer, shop=shop or self.shop1, status="completed", subtotal=subtotal,
            delivery_charge=Decimal("60"), total=subtotal + 60, shipping_name="x",
            shipping_phone="01712345678", shipping_address="x", shipping_city="x",
        )
        Delivery.objects.create(order=order, status="delivered", delivered_at=at(2026, *completed))
        Payment.objects.create(
            order=order, method="cod", amount=order.total, status="paid", paid_at=at(2026, *(paid or completed))
        )
        return order

    def refund(self, order, when):
        Payment.objects.filter(order=order).update(status="refunded", updated_at=at(2026, *when))

    def run_engine(self, today=None):
        return generate_statements(today or self.TODAY)


class EngineTests(Base):
    def test_rounding_is_half_up_per_order_and_delivery_is_excluded(self):
        self.assertEqual(commission_on(Decimal("10.05"), Decimal("10")), Decimal("1.01"))
        self.rate("10")
        self.sale("10.05", (1, 5))
        self.sale("10.05", (1, 6))
        self.run_engine()
        s = Statement.objects.get()
        self.assertEqual((s.sales_total, s.commission_due), (Decimal("20.10"), Decimal("2.02")))

    def test_month_is_the_later_of_completed_and_paid(self):
        self.rate("10")
        self.sale("100", completed=(1, 31), paid=(2, 1))
        self.run_engine()
        self.assertEqual(Statement.objects.get().month, date(2026, 2, 1))

    def test_month_boundary_uses_bangladesh_time(self):
        self.rate("10")
        order = self.sale("100", (1, 31))
        Delivery.objects.filter(order=order).update(delivered_at=at(2026, 2, 1, 0))
        self.run_engine()
        self.assertEqual(Statement.objects.get().month, date(2026, 2, 1))

    def test_unpaid_unfinished_and_current_month_orders_are_left_out(self):
        self.rate("10")
        Payment.objects.filter(order=self.sale("100", (1, 5))).update(status="pending")
        Order.objects.filter(pk=self.sale("100", (1, 6)).pk).update(status="shipped")
        self.sale("100", (4, 2))
        self.assertEqual(self.run_engine().created, [])

    def test_running_again_changes_nothing(self):
        self.rate("10")
        self.sale("100", (1, 5))
        self.run_engine()
        CommissionRate.objects.all().delete()
        self.rate("50")
        self.assertEqual(self.run_engine().created, [])
        self.assertEqual(Statement.objects.get().commission_due, Decimal("10.00"))

    def test_seller_rate_beats_default_and_follows_history(self):
        self.rate("10")
        self.rate("5", seller=self.seller)
        self.rate("8", start=date(2026, 2, 1), seller=self.seller)
        self.sale("100", (1, 5))
        self.sale("100", (2, 5))
        self.sale("100", (1, 5), shop=self.shop2)
        self.run_engine()
        mine = Statement.objects.filter(seller=self.seller).order_by("month")
        self.assertEqual([s.commission_due for s in mine], [Decimal("5.00"), Decimal("8.00")])
        self.assertEqual(Statement.objects.get(seller=self.shop2.owner).commission_due, Decimal("10.00"))

    def test_missing_rate_is_reported_and_nothing_is_skipped(self):
        self.rate("10", start=date(2026, 2, 1))
        self.sale("100", (1, 5))
        self.sale("100", (2, 5))
        result = self.run_engine()
        self.assertEqual(len(result.problems), 1)
        self.assertEqual(Statement.objects.count(), 0)

    def test_refund_after_the_month_is_taken_off_the_next_statement(self):
        self.rate("10")
        order = self.sale("500", (1, 5))
        self.run_engine(date(2026, 2, 2))
        self.refund(order, (2, 10))
        self.sale("800", (2, 12))
        self.run_engine()
        january, february = Statement.objects.order_by("month")
        self.assertEqual(january.commission_due, Decimal("50.00"))
        self.assertEqual(february.commission_due, Decimal("30.00"))
        self.assertEqual(StatementLine.objects.filter(order=order).count(), 2)

    def test_a_refund_bigger_than_the_sales_is_carried_forward(self):
        self.rate("10")
        order = self.sale("500", (1, 5))
        self.run_engine(date(2026, 2, 2))
        self.refund(order, (2, 10))
        self.run_engine(date(2026, 3, 2))
        february = Statement.objects.get(month=date(2026, 2, 1))
        self.assertEqual((february.commission_due, february.credit_carried), (Decimal("0"), Decimal("50.00")))
        self.sale("800", (3, 5))
        self.run_engine()
        self.assertEqual(Statement.objects.get(month=date(2026, 3, 1)).commission_due, Decimal("30.00"))

    def test_refund_before_the_statement_means_no_charge(self):
        self.rate("10")
        self.refund(self.sale("500", (1, 5)), (1, 20))
        self.assertEqual(self.run_engine().created, [])

    def test_december_rolls_into_the_next_year(self):
        self.assertEqual(next_month(date(2026, 12, 1)), date(2027, 1, 1))


class RatePageTests(Base):
    def test_only_the_administrator_can_set_rates(self):
        url = reverse("commission:rates")
        data = {"percent": "7.5", "effective_from": "2026-03"}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        for name in ["cust", "seller1"]:
            self.login(name)
            self.assertEqual(self.client.post(url, data).status_code, 403)
        self.assertEqual(CommissionRate.objects.count(), 0)
        self.login("boss")
        self.client.post(url, data)
        self.assertContains(self.client.get(url), "7.50%")
        self.assertEqual(CommissionRate.objects.get().effective_from, date(2026, 3, 1))


class TrackingTests(Base):
    def setUp(self):
        super().setUp()
        self.rate("10")
        self.sale("1000", (1, 5))
        self.run_engine()
        self.statement = Statement.objects.get()
        self.url = reverse("commission:statement", args=[self.statement.pk])

    def pay(self, amount, **extra):
        data = {"amount": amount, "paid_on": "2026-02-10", "method": "cash", **extra}
        return self.client.post(self.url, data)

    def current(self):
        return services.describe(services.with_paid(Statement.objects.all()).get())

    def test_partial_full_and_too_much(self):
        self.login("boss")
        self.pay("40.50")
        self.assertEqual((self.current().balance, self.current().status), (Decimal("59.50"), "Partly paid"))
        self.pay("60")  # more than the balance
        self.pay("10", method="bkash")  # no reference
        self.assertEqual(CommissionPayment.objects.count(), 1)
        self.pay("59.50")
        self.assertEqual((self.current().balance, self.current().status), (Decimal("0.00"), "Paid"))
        self.assertEqual(services.unpaid_commission(), Decimal("0.00"))

    def test_a_voided_payment_stays_but_does_not_count(self):
        self.login("boss")
        self.pay("100")
        payment = CommissionPayment.objects.get()
        self.client.post(reverse("commission:payment_void", args=[payment.pk]), {"reason": "Typed twice"})
        self.assertEqual(self.current().balance, Decimal("100.00"))
        self.assertContains(self.client.get(self.url), "Typed twice")

    def test_csv_is_exported_and_formulas_are_neutralised(self):
        User.objects.filter(pk=self.seller.pk).update(username="=cmd")
        self.login("boss")
        response = self.client.get(reverse("commission:overview") + "?month=2026-01&export=csv")
        text = response.content.decode("utf-8-sig")
        self.assertIn("'=cmd", text)
        self.assertIn("100.00", text)

    def test_access_matrix(self):
        admin_urls = [reverse("commission:overview"), reverse("commission:rates"), self.url]
        seller_urls = [reverse("my_commission:list"), reverse("my_commission:statement", args=[self.statement.pk])]
        for url in admin_urls + seller_urls:
            self.assertEqual(self.client.get(url).status_code, 302)
        self.login("cust")
        for url in admin_urls + seller_urls:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.login("seller1")
        for url in admin_urls:
            self.assertEqual(self.client.get(url).status_code, 403)
        for url in seller_urls:
            self.assertEqual(self.client.get(url).status_code, 200)
        self.login("boss")
        for url in admin_urls + [reverse("panel:dashboard")]:
            self.assertEqual(self.client.get(url).status_code, 200)
        for url in seller_urls:
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_a_seller_never_sees_another_sellers_money(self):
        self.login("seller2")
        url = reverse("my_commission:statement", args=[self.statement.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertNotContains(self.client.get(reverse("my_commission:list")), "1000.00")