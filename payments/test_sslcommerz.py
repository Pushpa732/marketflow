from unittest.mock import patch

from django.test import override_settings
from django.urls import reverse

from orders.models import Order
from orders.test_place_order import PlaceOrderTestBase

from .models import Payment
from .sslcommerz import GatewayError

GATEWAY = "https://sandbox.sslcommerz.com/pay/test"


@override_settings(SSLCOMMERZ_STORE_ID="test", SSLCOMMERZ_STORE_PASSWORD="test@ssl")
class SSLCommerzTests(PlaceOrderTestBase):
    def buy(self):
        self.login()
        self.add(self.shirt, 1)
        with patch("payments.sslcommerz.create_session", return_value=GATEWAY):
            response = self.place(payment_method="sslcommerz")
        return response, Payment.objects.get()

    def callback(self, payment, kind="success", valid=True):
        self.client.logout()  # the real callback arrives without the login cookie
        with patch("payments.sslcommerz.is_valid_payment", return_value=valid):
            return self.client.post(
                reverse("payments:gateway_callback", args=[kind]),
                {"tran_id": f"MF{payment.pk}XABCD1234", "val_id": "v1"},
            )

    def test_one_order_goes_straight_to_the_gateway(self):
        response, payment = self.buy()
        self.assertEqual(response.url, GATEWAY)
        self.assertEqual(payment.status, Payment.Status.PENDING)

    def test_valid_callback_marks_the_payment_paid(self):
        _, payment = self.buy()
        self.callback(payment)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PAID)

    def test_forged_callback_changes_nothing(self):
        _, payment = self.buy()
        self.callback(payment, valid=False)
        self.callback(payment, kind="fail")
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PENDING)

    def test_unknown_reference_is_refused(self):
        response = self.client.post(
            reverse("payments:gateway_callback", args=["success"]), {"tran_id": "MF999X1"}
        )
        self.assertEqual(response.status_code, 400)

    def test_seller_cannot_confirm_before_payment(self):
        _, payment = self.buy()
        self.client.logout()
        self.login("seller1")
        order = Order.objects.get()
        url = reverse("orders:seller_order_action", args=[order.order_number])
        self.client.post(url, {"action": "confirm"})
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)

    def test_gateway_error_keeps_the_order(self):
        self.login()
        self.add(self.shirt, 1)
        with patch("payments.sslcommerz.create_session", side_effect=GatewayError("down")):
            response = self.place(payment_method="sslcommerz")
        order = Order.objects.get()
        self.assertRedirects(
            response, reverse("orders:order_detail", args=[order.order_number]),
            fetch_redirect_response=False,
        )

    def test_terms_must_be_accepted(self):
        self.login()
        self.add(self.shirt, 1)
        self.place(agree_terms="")
        self.assertFalse(Order.objects.exists())

    def test_admin_records_a_refund(self):
        _, payment = self.buy()
        self.callback(payment)
        Order.objects.update(status=Order.Status.CANCELLED)
        self.customer.__class__.objects.create_superuser("boss", "b@x.com", "pass12345!")
        self.client.login(username="boss", password="pass12345!")
        self.assertContains(self.client.get(reverse("panel:online_payments")), "Mark as refunded")
        self.client.post(reverse("panel:mark_refunded", args=[payment.pk]))
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.REFUNDED)

    @override_settings(SSLCOMMERZ_STORE_ID="")
    def test_not_offered_without_credentials(self):
        self.login()
        self.add(self.shirt, 1)
        self.place(payment_method="sslcommerz")
        self.assertFalse(Order.objects.exists())