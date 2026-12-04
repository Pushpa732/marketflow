from decimal import Decimal

from django.urls import reverse

from orders.models import Order
from orders.test_order_lifecycle import LifecycleTestBase
from reviews.models import Review


class Phase7JourneyTest(LifecycleTestBase):
    def complete_order(self, product, quantity, method, username):
        order = self.place_order(product, quantity, method, username)
        self.seller_action(order, "confirm")
        if method == "bkash":
            self.customer_post(
                "payments:submit_transaction_id", order, {"transaction_id": "AAAAAA1111"}, username
            )
            self.payment_action(order, "paid")
        self.save_delivery(order)
        self.seller_action(order, "process")
        self.seller_action(order, "ship")
        if method == "cod":
            self.payment_action(order, "paid")
        self.seller_action(order, "complete")
        return order

    def seller_get(self, name, params=None, username="seller1"):
        self.client.logout()
        self.login(username)
        return self.client.get(reverse(name), params or {})

    def review(self, order, rating, comment, username):
        self.client.logout()
        self.login(username)
        item = order.items.get()
        return self.client.post(
            reverse("reviews:write_review", args=[item.pk]),
            {"rating": str(rating), "comment": comment},
        )

    def test_a_week_of_business_shows_up_in_every_report_and_review(self):
        # Two completed and paid orders, and one cancelled order.
        first = self.complete_order(self.shirt, 2, "bkash", "cust")   # 2 x 450 + 60 = 960
        second = self.complete_order(self.shirt, 1, "cod", "other")   # 450 + 60 = 510
        cancelled = self.place_order(self.shirt, 1, "cod", "other")
        self.customer_post("orders:cancel_order", cancelled, username="other")
        self.assertEqual(self.order_status(cancelled), Order.Status.CANCELLED)
        self.assertEqual(self.stock(self.shirt), 7)  # 10 - 2 - 1

        # Sales report: the cancelled order is placed but is not a sale.
        report = self.seller_get("reports:sales_report").context["report"]
        today = report["rows"][-1]
        self.assertEqual((today["placed"], today["accepted"], today["completed"], today["lost"]), (3, 2, 2, 1))
        self.assertEqual(today["sales"], Decimal("1470.00"))
        self.assertEqual(today["units"], 3)
        self.assertEqual(today["paid"], Decimal("1470.00"))
        self.assertEqual(today["unpaid"], Decimal("0.00"))

        # Best sellers and low stock.
        self.shirt.low_stock_threshold = 7
        self.shirt.save()
        products = self.seller_get("reports:products_report").context
        self.assertEqual([(r["name"], r["units"]) for r in products["best"]], [("Blue T-Shirt", 3)])
        self.assertEqual(products["best"][0]["revenue"], Decimal("1350.00"))
        self.assertEqual([p.name for p in products["low"]], ["Blue T-Shirt"])

        # Customers.
        customers = {r["customer_id"]: r for r in self.seller_get("reports:customers_report").context["page_obj"]}
        self.assertEqual(customers[self.customer.pk]["spent"], Decimal("960.00"))
        self.assertEqual(customers[self.other_customer.pk]["spent"], Decimal("510.00"))
        self.assertEqual(customers[self.other_customer.pk]["orders_count"], 2)
        self.assertTrue(customers[self.other_customer.pk]["returning"])

        # Reviews: only completed orders can be reviewed.
        self.review(cancelled, 5, "Should not work", "other")
        self.assertEqual(Review.objects.count(), 0)
        self.review(first, 5, "Excellent shirt", "cust")
        self.review(second, 4, "Good", "other")
        self.assertEqual(Review.objects.count(), 2)

        self.client.logout()
        shop_page = self.client.get(reverse("marketplace:shop_detail", args=[self.shop1.slug]))
        self.assertContains(shop_page, "4.5")
        self.assertContains(shop_page, "2 reviews")

        # The administrator hides one review: it disappears from the page and the score.
        Review.objects.filter(rating=4).update(is_visible=False)
        shop_page = self.client.get(reverse("marketplace:shop_detail", args=[self.shop1.slug]))
        self.assertContains(shop_page, "1 review")
        self.assertNotContains(shop_page, "2 reviews")

        # Another seller sees none of this.
        other_report = self.seller_get("reports:sales_report", username="seller2").context["report"]
        self.assertEqual(other_report["totals"]["placed"], 0)
        self.assertEqual(self.seller_get("reports:customers_report", username="seller2").context["total"], 0)