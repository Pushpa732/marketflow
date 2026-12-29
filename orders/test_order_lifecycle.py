from decimal import Decimal

from django.urls import reverse

from delivery.models import Delivery
from payments.models import Payment

from .models import Order
from .tests import CheckoutTestBase


class LifecycleTestBase(CheckoutTestBase):
    def setUp(self):
        super().setUp()
        self.shop1.bkash_number = "01711111111"
        self.shop1.save()

    # ---- customer actions ----
    def place_order(self, product, quantity, method="cod", username="cust"):
        """Log in as a customer, put the product in the cart, and place the order."""
        self.client.logout()
        self.login(username)
        self.client.post(reverse("cart:add", args=[product.pk]), {"quantity": str(quantity)})
        page = self.client.get(self.url)
        address = self.home if username == "cust" else self.others_address
        self.client.post(
            self.url,
            {
                "address": address.pk,
                "payment_method": method,
                "agree_terms": "yes",
                "expected_total": str(page.context["summary"]["grand_total"]),
            },
        )
        return Order.objects.latest("id")

    def customer_post(self, name, order, data=None, username="cust"):
        self.client.logout()
        self.login(username)
        return self.client.post(reverse(name, args=[order.order_number]), data or {})

    def customer_page(self, order, username="cust"):
        self.client.logout()
        self.login(username)
        return self.client.get(reverse("orders:order_detail", args=[order.order_number]))

    # ---- seller actions ----
    def seller_post(self, name, order, data, username="seller1"):
        self.client.logout()
        self.login(username)
        return self.client.post(reverse(name, args=[order.order_number]), data)

    def seller_action(self, order, action, username="seller1"):
        return self.seller_post("orders:seller_order_action", order, {"action": action}, username)

    def payment_action(self, order, action, username="seller1"):
        return self.seller_post(
            "payments:seller_payment_action", order, {"action": action}, username
        )

    def save_delivery(self, order, username="seller1"):
        data = {
            "courier": "Pathao",
            "tracking_number": "PTH-123456",
            "note": "Call before arriving",
        }
        return self.seller_post("delivery:seller_delivery", order, data, username)

    # ---- readers ----
    def order_status(self, order):
        order.refresh_from_db()
        return order.status

    def payment_status(self, order):
        return Payment.objects.get(order=order).status

    def delivery_status(self, order):
        return Delivery.objects.get(order=order).status

    def stock(self, product):
        product.refresh_from_db()
        return product.stock


class HappyPathTests(LifecycleTestBase):
    def test_prepaid_order_from_placement_to_completion(self):
        order = self.place_order(self.shirt, 2, "bkash")
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.total, Decimal("960.00"))  # 2 x 450 + 60 delivery
        self.assertEqual(self.payment_status(order), Payment.Status.PENDING)
        self.assertEqual(self.stock(self.shirt), 10)  # not reduced yet

        # The seller confirms: the stock is reduced.
        self.seller_action(order, "confirm")
        self.assertEqual(self.order_status(order), Order.Status.CONFIRMED)
        self.assertEqual(self.stock(self.shirt), 8)

        # The customer pays and enters the transaction ID.
        self.customer_post(
            "payments:submit_transaction_id", order, {"transaction_id": "8n7a6d5ee7"}
        )
        self.assertEqual(Payment.objects.get(order=order).transaction_id, "8N7A6D5EE7")

        # The seller verifies the payment. The order status does not change.
        self.payment_action(order, "paid")
        self.assertEqual(self.payment_status(order), Payment.Status.PAID)
        self.assertEqual(self.order_status(order), Order.Status.CONFIRMED)

        # Delivery: details, processing, shipping.
        self.save_delivery(order)
        self.seller_action(order, "process")
        self.seller_action(order, "ship")
        self.assertEqual(self.order_status(order), Order.Status.SHIPPED)
        self.assertEqual(self.delivery_status(order), Delivery.Status.IN_TRANSIT)

        # The customer can no longer cancel.
        self.customer_post("orders:cancel_order", order)
        self.assertEqual(self.order_status(order), Order.Status.SHIPPED)

        # Completion: all three statuses end in their final state.
        self.seller_action(order, "complete")
        self.assertEqual(self.order_status(order), Order.Status.COMPLETED)
        self.assertEqual(self.payment_status(order), Payment.Status.PAID)
        self.assertEqual(self.delivery_status(order), Delivery.Status.DELIVERED)
        self.assertEqual(self.stock(self.shirt), 8)

        # The customer sees the whole story on one page.
        page = self.customer_page(order)
        for text in [
            "Completed",
            "Payment confirmed",
            "Delivered on",
            "Pathao",
            "PTH-123456",
            "Call before arriving",
        ]:
            self.assertContains(page, text)

    def test_cash_on_delivery_order_is_paid_when_it_is_shipped(self):
        order = self.place_order(self.shirt, 1, "cod")
        self.seller_action(order, "confirm")
        self.seller_action(order, "process")

        # Too early: cash is collected at delivery.
        self.payment_action(order, "paid")
        self.assertEqual(self.payment_status(order), Payment.Status.PENDING)

        self.save_delivery(order)
        self.seller_action(order, "ship")
        self.payment_action(order, "paid")
        self.assertEqual(self.payment_status(order), Payment.Status.PAID)

        self.seller_action(order, "complete")
        self.assertEqual(self.order_status(order), Order.Status.COMPLETED)
        self.assertEqual(self.stock(self.shirt), 9)

    def test_a_failed_delivery_must_be_retried_before_completion(self):
        order = self.place_order(self.shirt, 1)
        self.seller_action(order, "confirm")
        self.save_delivery(order)
        self.seller_action(order, "process")
        self.seller_action(order, "ship")

        self.seller_post("delivery:seller_delivery_action", order, {"action": "failed"})
        self.assertEqual(self.delivery_status(order), Delivery.Status.FAILED)

        self.seller_action(order, "complete")  # refused while the delivery failed
        self.assertEqual(self.order_status(order), Order.Status.SHIPPED)

        self.seller_post("delivery:seller_delivery_action", order, {"action": "retry"})
        self.seller_action(order, "complete")
        self.assertEqual(self.order_status(order), Order.Status.COMPLETED)
        self.assertEqual(self.delivery_status(order), Delivery.Status.DELIVERED)


class CancelAndRejectPathTests(LifecycleTestBase):
    def test_customer_cancels_a_pending_order(self):
        order = self.place_order(self.shirt, 3)
        self.customer_post("orders:cancel_order", order)
        self.assertEqual(self.order_status(order), Order.Status.CANCELLED)
        self.assertEqual(self.stock(self.shirt), 10)
        self.assertEqual(self.payment_status(order), Payment.Status.PENDING)

        # The seller can no longer confirm it, and the pending count went down.
        self.seller_action(order, "confirm")
        self.assertEqual(self.order_status(order), Order.Status.CANCELLED)
        self.assertEqual(self.stock(self.shirt), 10)
        self.assertEqual(self.shop1.pending_order_count, 0)

        page = self.customer_page(order)
        self.assertContains(page, "Cancelled")
        self.assertNotContains(page, "Cancel order")

    def test_seller_rejects_a_pending_order(self):
        order = self.place_order(self.shirt, 3)
        self.seller_action(order, "reject")
        self.assertEqual(self.order_status(order), Order.Status.REJECTED)
        self.assertEqual(self.stock(self.shirt), 10)

        # A rejected order cannot be confirmed or cancelled afterwards.
        self.seller_action(order, "confirm")
        self.customer_post("orders:cancel_order", order)
        self.assertEqual(self.order_status(order), Order.Status.REJECTED)

        page = self.customer_page(order)
        self.assertContains(page, "Rejected")
        self.assertContains(page, "no payment is needed")

    def test_paid_order_that_is_cancelled_can_be_refunded(self):
        order = self.place_order(self.shirt, 1, "bkash")
        self.customer_post(
            "payments:submit_transaction_id", order, {"transaction_id": "AAAAAA1111"}
        )
        self.payment_action(order, "paid")  # allowed on a pending order
        self.customer_post("orders:cancel_order", order)
        self.assertEqual(self.order_status(order), Order.Status.CANCELLED)
        self.assertContains(self.customer_page(order), "about your refund")

        self.payment_action(order, "refunded")
        self.assertEqual(self.payment_status(order), Payment.Status.REFUNDED)


class StockAndIsolationTests(LifecycleTestBase):
    def test_two_orders_for_the_last_items_cannot_both_be_confirmed(self):
        self.shirt.stock = 3
        self.shirt.save()

        first = self.place_order(self.shirt, 3, username="cust")
        second = self.place_order(self.shirt, 2, username="other")

        self.seller_action(first, "confirm")
        self.assertEqual(self.stock(self.shirt), 0)

        response = self.seller_action(second, "confirm")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.order_status(second), Order.Status.PENDING)
        self.assertEqual(self.stock(self.shirt), 0)  # never negative

        self.seller_action(second, "reject")
        self.assertEqual(self.order_status(second), Order.Status.REJECTED)
        self.assertEqual(self.stock(self.shirt), 0)

    def test_a_cart_from_two_shops_creates_independent_orders(self):
        self.client.logout()
        self.login("cust")
        self.client.post(reverse("cart:add", args=[self.shirt.pk]), {"quantity": "1"})
        self.client.post(reverse("cart:add", args=[self.novel.pk]), {"quantity": "1"})
        page = self.client.get(self.url)
        self.client.post(
            self.url,
            {
                "address": self.home.pk,
                "payment_method": "cod",
                "agree_terms": "yes",
                "expected_total": str(page.context["summary"]["grand_total"]),
            },
        )
        orders = {order.shop_id: order for order in Order.objects.all()}
        order1, order2 = orders[self.shop1.pk], orders[self.shop2.pk]

        self.seller_action(order1, "confirm")
        self.assertEqual(self.order_status(order2), Order.Status.PENDING)
        self.assertEqual(self.stock(self.novel), 5)

        self.seller_action(order2, "confirm", username="seller2")
        self.assertEqual(self.stock(self.novel), 4)
        self.assertEqual(self.stock(self.shirt), 9)

    def test_other_sellers_and_customers_cannot_touch_the_order(self):
        order = self.place_order(self.shirt, 1, "bkash")

        # Another seller.
        for name, data in [
            ("orders:seller_order_action", {"action": "confirm"}),
            ("payments:seller_payment_action", {"action": "failed"}),
            ("delivery:seller_delivery", {"courier": "Pathao"}),
        ]:
            with self.subTest(name=name):
                response = self.seller_post(name, order, data, username="seller2")
                self.assertEqual(response.status_code, 404)

        # Another customer.
        for name in ["orders:cancel_order", "payments:submit_transaction_id"]:
            with self.subTest(name=name):
                response = self.customer_post(
                    name, order, {"transaction_id": "AAAAAA1111"}, username="other"
                )
                self.assertEqual(response.status_code, 404)
        self.assertEqual(self.customer_page(order, "other").status_code, 404)

        # Nothing changed.
        self.assertEqual(self.order_status(order), Order.Status.PENDING)
        self.assertEqual(self.payment_status(order), Payment.Status.PENDING)
        self.assertEqual(Payment.objects.get(order=order).transaction_id, "")
        self.assertFalse(Delivery.objects.filter(order=order).exists())

    def test_pending_count_follows_the_order_life(self):
        first = self.place_order(self.shirt, 1)
        second = self.place_order(self.shirt, 1)
        self.assertEqual(self.shop1.pending_order_count, 2)

        self.seller_action(first, "confirm")
        self.assertEqual(self.shop1.pending_order_count, 1)

        self.seller_action(second, "reject")
        self.assertEqual(self.shop1.pending_order_count, 0)