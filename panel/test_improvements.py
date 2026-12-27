import re
from datetime import date
from decimal import Decimal

from django.core import mail
from django.core.cache import cache
from django.urls import reverse

from accounts.models import User
from commission.models import CommissionPayment, CommissionRate, Statement
from delivery.models import Delivery
from orders.models import Order, OrderItem
from orders.tests import PASSWORD, CheckoutTestBase
from payments.models import Payment
from shops.models import Shop

from . import suspension


class Base(CheckoutTestBase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.admin = User.objects.create_user(username="boss", password=PASSWORD, role="admin")


class SuspensionEvasionTests(Base):
    def test_a_suspended_seller_cannot_open_or_publish_another_business(self):
        second = Shop.objects.create(owner=self.shop1.owner, name="Second", description="d")
        suspension.suspend_shop(self.admin, self.shop1, "fraud")
        self.login("seller1")
        self.client.post(reverse("shops:business_create"), {"name": "Third", "description": "d"})
        self.assertFalse(Shop.objects.filter(name="Third").exists())
        self.client.post(reverse("shops:business_select", args=[second.pk]))
        self.client.post(reverse("shops:toggle_publish"))
        second.refresh_from_db()
        self.assertFalse(second.is_published)


class ReturnTests(Base):
    def order(self, delivery_status):
        order = Order.objects.create(
            customer=self.customer, shop=self.shop1, status="shipped", subtotal=Decimal("900"),
            delivery_charge=Decimal("60"), total=Decimal("960"), shipping_name="x",
            shipping_phone="01712345678", shipping_address="x", shipping_city="x",
        )
        OrderItem.objects.create(order=order, product=self.shirt, product_name="s", unit_price=450, quantity=2)
        Delivery.objects.create(order=order, courier="Pathao", status=delivery_status)
        Payment.objects.create(order=order, method="cod", amount=order.total)
        return order

    def send(self, order):
        url = reverse("delivery:seller_delivery_action", args=[order.order_number])
        self.client.post(url, {"action": "return"})
        order.refresh_from_db()
        self.shirt.refresh_from_db()

    def test_failed_delivery_cancels_the_order_and_restores_stock_once(self):
        order = self.order("failed")
        self.login("seller1")
        self.send(order)
        self.send(order)
        self.assertEqual((order.status, self.shirt.stock), ("cancelled", 12))
        self.login("boss")
        self.assertContains(self.client.get(reverse("commission:check")), order.order_number)

    def test_only_after_a_failure_and_only_the_owner(self):
        order = self.order("in_transit")
        self.login("seller1")
        self.send(order)
        Delivery.objects.update(status="failed")
        self.login("seller2")
        self.send(order)
        self.assertEqual((order.status, self.shirt.stock), ("shipped", 10))


class CheckReportAccessTests(Base):
    def test_only_the_administrator(self):
        url = reverse("commission:check")
        for name in ["cust", "seller1"]:
            self.login(name)
            self.assertEqual(self.client.get(url).status_code, 403)


class PasswordTests(Base):
    def login_with(self, password):
        return self.client.post(reverse("accounts:login"), {"username": "cust", "password": password})

    def test_five_wrong_passwords_lock_the_account_for_a_while(self):
        for _ in range(5):
            self.login_with("wrong")
        self.assertContains(self.login_with(PASSWORD), "Too many wrong passwords")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_forgot_password(self):
        User.objects.filter(pk=self.customer.pk).update(email="c@example.com")
        self.client.post(reverse("accounts:password_reset"), {"email": "c@example.com"})
        link = re.search(r"http://testserver(\S+)", mail.outbox[0].body)[1]
        form_url = self.client.get(link).url
        new = "Another#Pass2027"
        self.client.post(form_url, {"new_password1": new, "new_password2": new})
        self.assertTrue(User.objects.get(pk=self.customer.pk).check_password(new))

    def test_a_customer_can_change_the_password(self):
        self.login()
        new = "Another#Pass2027"
        self.client.post(
            reverse("accounts:my_password"),
            {"old_password": PASSWORD, "new_password1": new, "new_password2": new},
        )
        self.assertTrue(User.objects.get(pk=self.customer.pk).check_password(new))


class NegativeMoneyTests(Base):
    def test_commission_rate_cannot_be_negative_or_above_100(self):
        self.login("boss")
        for value in ["-1", "101", "NaN"]:
            self.client.post(reverse("commission:rates"), {"percent": value, "effective_from": "2026-01"})
        self.assertEqual(CommissionRate.objects.count(), 0)

    def test_commission_payment_cannot_be_zero_or_negative(self):
        statement = Statement.objects.create(
            seller=self.shop1.owner, month=date(2026, 1, 1), rate=10, commission_due=Decimal("100")
        )
        self.login("boss")
        for value in ["-50", "0", "NaN"]:
            self.client.post(
                reverse("commission:statement", args=[statement.pk]),
                {"amount": value, "paid_on": "2026-02-01", "method": "cash"},
            )
        self.assertEqual(CommissionPayment.objects.count(), 0)