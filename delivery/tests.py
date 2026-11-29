from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from orders.models import Order
from orders.test_seller_orders import SellerOrderTestBase
from payments.models import Payment

from .models import Delivery, tracking_number_validator
from .services import (
    DeliveryActionError,
    apply_delivery_action,
    available_delivery_actions,
)


class DeliveryTestBase(SellerOrderTestBase):
    def order_in(self, status, **extra):
        return self.make_order(self.shop1, status=status, **extra)

    def make_delivery(self, order, **fields):
        return Delivery.objects.create(order=order, **fields)

    def delivery_url(self, order):
        return reverse("delivery:seller_delivery", args=[order.order_number])

    def save_delivery(self, order, **fields):
        data = {"courier": "Pathao", "tracking_number": "PTH123456", "note": ""}
        data.update(fields)
        return self.client.post(self.delivery_url(order), data)

    def order_action(self, order, action, follow=False):
        url = reverse("orders:seller_order_action", args=[order.order_number])
        return self.client.post(url, {"action": action}, follow=follow)

    def delivery_action(self, order, action, follow=False):
        url = reverse("delivery:seller_delivery_action", args=[order.order_number])
        return self.client.post(url, {"action": action}, follow=follow)

    def order_status(self, order):
        order.refresh_from_db()
        return order.status

    def delivery_status(self, order):
        return Delivery.objects.get(order=order).status

    def customer_page(self, order):
        return self.client.get(reverse("orders:order_detail", args=[order.order_number]))


class DeliveryModelTests(DeliveryTestBase):
    def test_new_delivery_is_preparing(self):
        delivery = self.make_delivery(self.order_in(Order.Status.CONFIRMED))
        self.assertEqual(delivery.status, Delivery.Status.PREPARING)
        self.assertIsNone(delivery.shipped_at)

    def test_an_order_has_only_one_delivery(self):
        order = self.order_in(Order.Status.CONFIRMED)
        self.make_delivery(order)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make_delivery(order)

    def test_tracking_number_format(self):
        tracking_number_validator("PTH-123456")
        for bad in ["ab", "bad number!", "x" * 41]:
            with self.subTest(value=bad):
                with self.assertRaises(ValidationError):
                    tracking_number_validator(bad)


class SaveDeliveryTests(DeliveryTestBase):
    def test_details_can_be_saved_for_active_orders(self):
        self.login("seller1")
        for status in [Order.Status.CONFIRMED, Order.Status.PROCESSING, Order.Status.SHIPPED]:
            with self.subTest(status=status):
                order = self.order_in(status)
                self.save_delivery(order, note="Call before arriving")
                delivery = Delivery.objects.get(order=order)
                self.assertEqual(delivery.courier, "Pathao")
                self.assertEqual(delivery.tracking_number, "PTH123456")
                self.assertEqual(delivery.note, "Call before arriving")

    def test_details_cannot_be_saved_for_other_statuses(self):
        self.login("seller1")
        for status in [
            Order.Status.PENDING,
            Order.Status.REJECTED,
            Order.Status.CANCELLED,
            Order.Status.COMPLETED,
        ]:
            with self.subTest(status=status):
                order = self.order_in(status)
                self.save_delivery(order)
                self.assertFalse(Delivery.objects.filter(order=order).exists())

    def test_saving_twice_updates_the_same_record(self):
        order = self.order_in(Order.Status.CONFIRMED)
        self.login("seller1")
        self.save_delivery(order, courier="Pathao")
        self.save_delivery(order, courier="RedX")
        self.assertEqual(Delivery.objects.filter(order=order).count(), 1)
        self.assertEqual(Delivery.objects.get(order=order).courier, "RedX")

    def test_courier_may_be_empty_before_shipping(self):
        order = self.order_in(Order.Status.PROCESSING)
        self.login("seller1")
        self.save_delivery(order, courier="", tracking_number="")
        self.assertEqual(Delivery.objects.get(order=order).courier, "")

    def test_courier_is_required_for_a_shipped_order(self):
        order = self.order_in(Order.Status.SHIPPED)
        self.make_delivery(order, courier="Pathao", status=Delivery.Status.IN_TRANSIT)
        self.login("seller1")
        response = self.save_delivery(order, courier="")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Delivery.objects.get(order=order).courier, "Pathao")

    def test_tracking_number_is_optional(self):
        order = self.order_in(Order.Status.CONFIRMED)
        self.login("seller1")
        self.save_delivery(order, tracking_number="")
        self.assertEqual(Delivery.objects.get(order=order).tracking_number, "")

    def test_invalid_tracking_numbers_are_rejected(self):
        order = self.order_in(Order.Status.CONFIRMED)
        self.login("seller1")
        for bad in ["ab", "bad number!", "x" * 41]:
            with self.subTest(value=bad):
                response = self.save_delivery(order, tracking_number=bad)
                self.assertEqual(response.status_code, 200)
                self.assertFalse(Delivery.objects.filter(order=order).exists())

    def test_a_note_longer_than_200_characters_is_rejected(self):
        order = self.order_in(Order.Status.CONFIRMED)
        self.login("seller1")
        self.save_delivery(order, note="n" * 201)
        self.assertFalse(Delivery.objects.filter(order=order).exists())

    def test_page_shows_the_form_for_a_confirmed_order(self):
        order = self.order_in(Order.Status.CONFIRMED)
        self.login("seller1")
        response = self.client.get(self.delivery_url(order))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Courier")

    def test_page_explains_when_details_cannot_be_entered_yet(self):
        order = self.order_in(Order.Status.PENDING)
        self.login("seller1")
        response = self.client.get(self.delivery_url(order))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "after you confirm")

    def test_another_seller_cannot_open_or_change_the_delivery(self):
        order = self.order_in(Order.Status.CONFIRMED)
        self.login("seller2")
        self.assertEqual(self.client.get(self.delivery_url(order)).status_code, 404)
        self.assertEqual(self.save_delivery(order).status_code, 404)
        self.assertFalse(Delivery.objects.filter(order=order).exists())

    def test_customer_and_visitor_cannot_use_the_delivery_page(self):
        order = self.order_in(Order.Status.CONFIRMED)
        response = self.client.get(self.delivery_url(order))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

        self.login("cust")
        self.assertEqual(self.client.get(self.delivery_url(order)).status_code, 403)


class ShipAndCompleteTests(DeliveryTestBase):
    def test_shipping_needs_delivery_details(self):
        order = self.order_in(Order.Status.PROCESSING)
        self.login("seller1")
        response = self.order_action(order, "ship", follow=True)
        self.assertContains(response, "courier name")
        self.assertEqual(self.order_status(order), Order.Status.PROCESSING)

    def test_shipping_needs_a_courier_name(self):
        order = self.order_in(Order.Status.PROCESSING)
        self.make_delivery(order, courier="")
        self.login("seller1")
        self.order_action(order, "ship")
        self.assertEqual(self.order_status(order), Order.Status.PROCESSING)

    def test_shipping_starts_the_delivery(self):
        order = self.order_in(Order.Status.PROCESSING)
        self.make_delivery(order, courier="Pathao")
        self.login("seller1")
        self.order_action(order, "ship")
        self.assertEqual(self.order_status(order), Order.Status.SHIPPED)
        delivery = Delivery.objects.get(order=order)
        self.assertEqual(delivery.status, Delivery.Status.IN_TRANSIT)
        self.assertIsNotNone(delivery.shipped_at)

    def test_completing_marks_the_delivery_as_delivered(self):
        order = self.order_in(Order.Status.SHIPPED)
        self.make_delivery(order, courier="Pathao", status=Delivery.Status.IN_TRANSIT)
        self.login("seller1")
        self.order_action(order, "complete")
        self.assertEqual(self.order_status(order), Order.Status.COMPLETED)
        delivery = Delivery.objects.get(order=order)
        self.assertEqual(delivery.status, Delivery.Status.DELIVERED)
        self.assertIsNotNone(delivery.delivered_at)

    def test_a_failed_delivery_blocks_completion(self):
        order = self.order_in(Order.Status.SHIPPED)
        self.make_delivery(order, courier="Pathao", status=Delivery.Status.FAILED)
        self.login("seller1")
        response = self.order_action(order, "complete", follow=True)
        self.assertContains(response, "The delivery failed")
        self.assertEqual(self.order_status(order), Order.Status.SHIPPED)

    def test_completing_an_old_shipped_order_without_a_delivery_record(self):
        order = self.order_in(Order.Status.SHIPPED)
        self.login("seller1")
        self.order_action(order, "complete")
        self.assertEqual(self.order_status(order), Order.Status.COMPLETED)
        self.assertEqual(self.delivery_status(order), Delivery.Status.DELIVERED)

    def test_delivery_changes_never_change_the_payment_status(self):
        order = self.order_in(Order.Status.PROCESSING, method=Payment.Method.BKASH)
        self.make_delivery(order, courier="Pathao")
        self.login("seller1")
        self.order_action(order, "ship")
        self.order_action(order, "complete")
        self.assertEqual(Payment.objects.get(order=order).status, Payment.Status.PENDING)


class DeliveryActionTests(DeliveryTestBase):
    def shipped_order(self, status=Delivery.Status.IN_TRANSIT):
        order = self.order_in(Order.Status.SHIPPED)
        self.make_delivery(order, courier="Pathao", status=status)
        return order

    def test_a_delivery_on_the_way_can_be_marked_failed(self):
        order = self.shipped_order()
        self.login("seller1")
        self.delivery_action(order, "failed")
        self.assertEqual(self.delivery_status(order), Delivery.Status.FAILED)
        self.assertEqual(self.order_status(order), Order.Status.SHIPPED)

    def test_a_failed_delivery_can_be_retried(self):
        order = self.shipped_order(Delivery.Status.FAILED)
        self.login("seller1")
        self.delivery_action(order, "retry")
        self.assertEqual(self.delivery_status(order), Delivery.Status.IN_TRANSIT)

    def test_retry_is_refused_when_the_delivery_is_not_failed(self):
        order = self.shipped_order()
        self.login("seller1")
        self.delivery_action(order, "retry")
        self.assertEqual(self.delivery_status(order), Delivery.Status.IN_TRANSIT)

    def test_failing_is_refused_when_the_delivery_is_not_on_the_way(self):
        order = self.order_in(Order.Status.SHIPPED)
        self.make_delivery(order, courier="Pathao", status=Delivery.Status.PREPARING)
        self.login("seller1")
        self.delivery_action(order, "failed")
        self.assertEqual(self.delivery_status(order), Delivery.Status.PREPARING)

    def test_problems_cannot_be_recorded_after_the_order_is_completed(self):
        order = self.order_in(Order.Status.COMPLETED)
        self.make_delivery(order, courier="Pathao", status=Delivery.Status.IN_TRANSIT)
        self.login("seller1")
        self.delivery_action(order, "failed")
        self.assertEqual(self.delivery_status(order), Delivery.Status.IN_TRANSIT)

    def test_unknown_action_is_refused(self):
        order = self.shipped_order()
        self.login("seller1")
        self.delivery_action(order, "delete")
        self.assertEqual(self.delivery_status(order), Delivery.Status.IN_TRANSIT)

    def test_order_without_delivery_details_is_handled(self):
        order = self.order_in(Order.Status.SHIPPED)
        self.login("seller1")
        response = self.delivery_action(order, "failed", follow=True)
        self.assertContains(response, "no delivery details yet")

    def test_another_seller_cannot_change_the_delivery(self):
        order = self.shipped_order()
        self.login("seller2")
        self.assertEqual(self.delivery_action(order, "failed").status_code, 404)
        self.assertEqual(self.delivery_status(order), Delivery.Status.IN_TRANSIT)

    def test_customer_cannot_use_delivery_actions(self):
        order = self.shipped_order()
        self.login("cust")
        self.assertEqual(self.delivery_action(order, "failed").status_code, 403)

    def test_actions_require_a_post_request(self):
        order = self.shipped_order()
        self.login("seller1")
        url = reverse("delivery:seller_delivery_action", args=[order.order_number])
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_service_function_refuses_the_wrong_shop(self):
        order = self.shipped_order()
        with self.assertRaises(DeliveryActionError):
            apply_delivery_action(order.pk, self.shop2, "failed")

    def test_available_buttons_depend_on_the_delivery_status(self):
        order = self.shipped_order()
        delivery = Delivery.objects.get(order=order)
        self.assertEqual(
            [b["action"] for b in available_delivery_actions(delivery, order)], ["failed"]
        )
        delivery.status = Delivery.Status.FAILED
        self.assertEqual(
            [b["action"] for b in available_delivery_actions(delivery, order)], ["retry"]
        )
        delivery.status = Delivery.Status.DELIVERED
        self.assertEqual(available_delivery_actions(delivery, order), [])


class OrderPageDeliveryTests(DeliveryTestBase):
    def test_customer_is_told_when_nothing_has_shipped_yet(self):
        order = self.order_in(Order.Status.CONFIRMED)
        self.login("cust")
        self.assertContains(self.customer_page(order), "has not been shipped yet")

    def test_customer_sees_no_delivery_box_for_a_pending_order(self):
        order = self.order_in(Order.Status.PENDING)
        self.login("cust")
        self.assertNotContains(self.customer_page(order), "has not been shipped yet")

    def test_customer_sees_courier_tracking_note_and_status(self):
        order = self.order_in(Order.Status.SHIPPED)
        self.make_delivery(
            order,
            courier="Pathao",
            tracking_number="PTH123456",
            note="Call before arriving",
            status=Delivery.Status.IN_TRANSIT,
            shipped_at=timezone.now(),
        )
        self.login("cust")
        page = self.customer_page(order)
        self.assertContains(page, "Pathao")
        self.assertContains(page, "PTH123456")
        self.assertContains(page, "Call before arriving")
        self.assertContains(page, "On the way")

    def test_customer_sees_the_delivery_date(self):
        order = self.order_in(Order.Status.COMPLETED)
        self.make_delivery(
            order,
            courier="Pathao",
            status=Delivery.Status.DELIVERED,
            delivered_at=timezone.now(),
        )
        self.login("cust")
        self.assertContains(self.customer_page(order), "Delivered on")

    def test_customer_is_told_about_a_failed_delivery(self):
        order = self.order_in(Order.Status.SHIPPED)
        self.make_delivery(order, courier="Pathao", status=Delivery.Status.FAILED)
        self.login("cust")
        self.assertContains(self.customer_page(order), "could not be completed")

    def test_seller_page_offers_to_add_delivery_details(self):
        order = self.order_in(Order.Status.CONFIRMED)
        self.login("seller1")
        page = self.client.get(self.detail_url(order))
        self.assertContains(page, "Add delivery details")

    def test_seller_page_offers_to_edit_existing_details(self):
        order = self.order_in(Order.Status.PROCESSING)
        self.make_delivery(order, courier="Pathao")
        self.login("seller1")
        page = self.client.get(self.detail_url(order))
        self.assertContains(page, "Edit delivery details")
        self.assertContains(page, "Pathao")

    def test_seller_page_explains_that_pending_orders_need_confirmation_first(self):
        order = self.order_in(Order.Status.PENDING)
        self.login("seller1")
        page = self.client.get(self.detail_url(order))
        self.assertContains(page, "after you confirm the order")