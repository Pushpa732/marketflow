from decimal import Decimal

from django.urls import reverse

from payments.models import Payment

from .models import Order, OrderItem
from .test_seller_orders import SellerOrderTestBase
from .workflow import OrderTransitionError, apply_seller_action, cancel_pending_order


class CancelTestBase(SellerOrderTestBase):
    def cancel(self, order, follow=False):
        url = reverse("orders:cancel_order", args=[order.order_number])
        return self.client.post(url, follow=follow)

    def status(self, order):
        order.refresh_from_db()
        return order.status

    def customer_page(self, order):
        return self.client.get(reverse("orders:order_detail", args=[order.order_number]))


class CancelTests(CancelTestBase):
    def test_customer_can_cancel_a_pending_order(self):
        self.login("cust")
        response = self.cancel(self.pending_a)
        self.assertRedirects(
            response, reverse("orders:order_detail", args=[self.pending_a.order_number])
        )
        self.assertEqual(self.status(self.pending_a), Order.Status.CANCELLED)

    def test_success_message_is_shown(self):
        self.login("cust")
        response = self.cancel(self.pending_a, follow=True)
        self.assertContains(response, "has been cancelled")

    def test_cancelling_does_not_touch_the_stock_or_the_payment(self):
        order = self.make_order(self.shop1)
        OrderItem.objects.create(
            order=order,
            product=self.shirt,
            product_name="Blue T-Shirt",
            unit_price=Decimal("450.00"),
            quantity=3,
        )
        self.login("cust")
        self.cancel(order)
        self.shirt.refresh_from_db()
        self.assertEqual(self.shirt.stock, 10)
        self.assertEqual(Payment.objects.get(order=order).status, Payment.Status.PENDING)

    def test_orders_that_are_no_longer_pending_cannot_be_cancelled(self):
        self.login("cust")
        for status in [
            Order.Status.CONFIRMED,
            Order.Status.PROCESSING,
            Order.Status.SHIPPED,
            Order.Status.COMPLETED,
            Order.Status.REJECTED,
        ]:
            with self.subTest(status=status):
                order = self.make_order(self.shop1, status=status)
                self.cancel(order)
                self.assertEqual(self.status(order), status)

    def test_the_refusal_is_explained(self):
        order = self.make_order(self.shop1, status=Order.Status.CONFIRMED)
        self.login("cust")
        response = self.cancel(order, follow=True)
        self.assertContains(response, "can no longer be cancelled")

    def test_cancelling_twice_is_explained(self):
        self.login("cust")
        self.cancel(self.pending_a)
        response = self.cancel(self.pending_a, follow=True)
        self.assertContains(response, "already cancelled")

    def test_the_seller_cannot_confirm_a_cancelled_order(self):
        self.login("cust")
        self.cancel(self.pending_a)
        with self.assertRaises(OrderTransitionError):
            apply_seller_action(self.pending_a.pk, self.shop1, "confirm")
        self.assertEqual(self.status(self.pending_a), Order.Status.CANCELLED)

    def test_the_customer_cannot_cancel_after_the_seller_confirmed(self):
        Order.objects.filter(pk=self.pending_a.pk).update(status=Order.Status.CONFIRMED)
        self.login("cust")
        self.cancel(self.pending_a)
        self.assertEqual(self.status(self.pending_a), Order.Status.CONFIRMED)


class CancelAccessTests(CancelTestBase):
    def test_another_customer_cannot_cancel_the_order(self):
        self.login("other")
        response = self.cancel(self.pending_a)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.status(self.pending_a), Order.Status.PENDING)

    def test_seller_cannot_use_the_customer_cancel_button(self):
        self.login("seller1")
        self.assertEqual(self.cancel(self.pending_a).status_code, 403)
        self.assertEqual(self.status(self.pending_a), Order.Status.PENDING)

    def test_visitor_is_sent_to_login(self):
        response = self.cancel(self.pending_a)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)
        self.assertEqual(self.status(self.pending_a), Order.Status.PENDING)

    def test_cancelling_requires_a_post_request(self):
        self.login("cust")
        url = reverse("orders:cancel_order", args=[self.pending_a.order_number])
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_service_function_refuses_another_customer(self):
        with self.assertRaises(OrderTransitionError):
            cancel_pending_order(self.pending_a.pk, self.other_customer)
        self.assertEqual(self.status(self.pending_a), Order.Status.PENDING)


class SellerSideEffectsTests(CancelTestBase):
    def test_the_pending_count_goes_down(self):
        self.assertEqual(self.shop1.pending_order_count, 1)
        self.login("cust")
        self.cancel(self.pending_a)
        self.assertEqual(self.shop1.pending_order_count, 0)

    def test_the_seller_sees_the_order_under_the_cancelled_tab(self):
        self.login("cust")
        self.cancel(self.pending_a)
        self.client.logout()
        self.login("seller1")
        response = self.client.get(self.list_url)
        counts = {tab["value"]: tab["count"] for tab in response.context["tabs"]}
        self.assertEqual(counts["cancelled"], 1)
        self.assertEqual(counts["pending"], 0)

    def test_the_seller_sees_no_actions_on_a_cancelled_order(self):
        self.login("cust")
        self.cancel(self.pending_a)
        self.client.logout()
        self.login("seller1")
        page = self.client.get(self.detail_url(self.pending_a))
        self.assertContains(page, "No further actions")


class OrderPageTests(CancelTestBase):
    def test_a_pending_order_shows_the_cancel_button(self):
        self.login("cust")
        page = self.customer_page(self.pending_a)
        self.assertContains(page, "Cancel order")

    def test_a_confirmed_order_explains_how_to_cancel(self):
        self.shop1.contact_phone = "01711111111"
        self.shop1.save()
        order = self.make_order(self.shop1, status=Order.Status.CONFIRMED)
        self.login("cust")
        page = self.customer_page(order)
        self.assertContains(page, "can no longer be cancelled here")
        self.assertContains(page, "01711111111")
        self.assertNotContains(page, "Cancel order")

    def test_finished_orders_show_no_cancel_button(self):
        self.login("cust")
        for status in [Order.Status.COMPLETED, Order.Status.REJECTED, Order.Status.CANCELLED]:
            with self.subTest(status=status):
                order = self.make_order(self.shop1, status=status)
                self.assertNotContains(self.customer_page(order), "Cancel order")

    def test_a_cancelled_cash_order_no_longer_asks_for_payment(self):
        self.login("cust")
        self.cancel(self.pending_a)
        page = self.customer_page(self.pending_a)
        self.assertContains(page, "no payment is needed")
        self.assertNotContains(page, "in cash when your order is delivered")

    def test_paid_order_that_is_cancelled_gets_a_refund_note_and_the_seller_can_refund(self):
        order = self.make_order(
            self.shop1, method=Payment.Method.BKASH, transaction_id="8N7A6D5EE7"
        )
        Payment.objects.filter(order=order).update(status=Payment.Status.PAID)

        self.login("cust")
        self.cancel(order)
        self.assertContains(self.customer_page(order), "about your refund")

        self.client.logout()
        self.login("seller1")
        self.client.post(
            reverse("payments:seller_payment_action", args=[order.order_number]),
            {"action": "refunded"},
        )
        self.assertEqual(Payment.objects.get(order=order).status, Payment.Status.REFUNDED)