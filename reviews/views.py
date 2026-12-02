from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from orders.models import Order, OrderItem
from orders.test_seller_orders import SellerOrderTestBase

from .models import Review
from .services import ReviewError, check_can_review, create_review, reviewable_items
from .stats import product_rating_summary, shop_rating_summary, star_distribution


class ReviewTestBase(SellerOrderTestBase):
    def item_of(self, shop=None, status=Order.Status.COMPLETED, customer=None, product=None):
        """A purchased item in an order with the given status."""
        order = self.make_order(shop or self.shop1, customer=customer, status=status)
        item = order.items.get()
        if product is not None:
            item.product = product
            item.save()
        return item

    def make_review(self, item, rating=5, comment="", visible=True):
        return Review.objects.create(
            order_item=item,
            customer=item.order.customer,
            shop=item.order.shop,
            product=item.product,
            rating=rating,
            comment=comment,
            is_visible=visible,
        )


class ReviewModelTests(ReviewTestBase):
    def test_a_new_review_is_visible(self):
        review = self.make_review(self.item_of())
        self.assertTrue(review.is_visible)

    def test_an_item_can_have_only_one_review(self):
        item = self.item_of()
        self.make_review(item)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make_review(item, rating=3)

    def test_the_database_refuses_ratings_outside_1_to_5(self):
        for rating in [0, 6]:
            with self.subTest(rating=rating):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        self.make_review(self.item_of(), rating=rating)

    def test_validators_refuse_ratings_outside_1_to_5(self):
        item = self.item_of()
        for rating in [0, 6]:
            with self.subTest(rating=rating):
                review = Review(
                    order_item=item,
                    customer=item.order.customer,
                    shop=item.order.shop,
                    rating=rating,
                )
                with self.assertRaises(ValidationError):
                    review.clean_fields()

    def test_a_comment_over_1000_characters_is_refused(self):
        item = self.item_of()
        review = Review(
            order_item=item,
            customer=item.order.customer,
            shop=item.order.shop,
            rating=5,
            comment="x" * 1001,
        )
        with self.assertRaises(ValidationError):
            review.clean_fields()

    def test_newest_review_comes_first(self):
        first = self.make_review(self.item_of())
        second = self.make_review(self.item_of())
        self.assertEqual(list(Review.objects.all()), [second, first])

    def test_a_review_survives_when_the_product_is_deleted(self):
        item = self.item_of(product=self.shirt)
        review = self.make_review(item)
        self.shirt.delete()
        review.refresh_from_db()
        self.assertIsNone(review.product)
        self.assertEqual(review.shop, self.shop1)

    def test_a_customer_with_reviews_cannot_be_deleted(self):
        self.make_review(self.item_of())
        with self.assertRaises(ProtectedError):
            self.customer.delete()

    def test_clean_checks_the_review_matches_the_order(self):
        item = self.item_of()
        wrong_customer = Review(
            order_item=item, customer=self.other_customer, shop=item.order.shop, rating=4
        )
        with self.assertRaises(ValidationError):
            wrong_customer.clean()

        wrong_shop = Review(
            order_item=item, customer=item.order.customer, shop=self.shop2, rating=4
        )
        with self.assertRaises(ValidationError):
            wrong_shop.clean()

    def test_clean_refuses_a_review_for_an_order_that_is_not_completed(self):
        item = self.item_of(status=Order.Status.SHIPPED)
        review = Review(
            order_item=item, customer=item.order.customer, shop=item.order.shop, rating=4
        )
        with self.assertRaises(ValidationError):
            review.clean()


class EligibilityTests(ReviewTestBase):
    def test_the_buyer_can_review_an_item_of_a_completed_order(self):
        item = self.item_of()
        self.assertIsNone(check_can_review(self.customer, item))

    def test_other_order_statuses_cannot_be_reviewed(self):
        for status in [
            Order.Status.PENDING,
            Order.Status.CONFIRMED,
            Order.Status.PROCESSING,
            Order.Status.SHIPPED,
            Order.Status.REJECTED,
            Order.Status.CANCELLED,
        ]:
            with self.subTest(status=status):
                item = self.item_of(status=status)
                self.assertIn(
                    "after your order is completed", check_can_review(self.customer, item)
                )

    def test_another_customer_cannot_review_the_item(self):
        item = self.item_of()
        self.assertIn("products you bought", check_can_review(self.other_customer, item))

    def test_an_item_cannot_be_reviewed_twice(self):
        item = self.item_of()
        self.make_review(item)
        self.assertIn("already reviewed", check_can_review(self.customer, item))

    def test_reviewable_items_lists_only_completed_unreviewed_items_of_the_customer(self):
        completed = self.item_of()
        reviewed = self.item_of()
        self.make_review(reviewed)
        self.item_of(status=Order.Status.SHIPPED)
        self.item_of(customer=self.other_customer)

        self.assertEqual(list(reviewable_items(self.customer)), [completed])


class CreateReviewTests(ReviewTestBase):
    def test_a_review_copies_shop_product_and_customer_from_the_order(self):
        item = self.item_of(product=self.shirt)
        review = create_review(self.customer, item.pk, 4, "Good quality")
        self.assertEqual(review.customer, self.customer)
        self.assertEqual(review.shop, self.shop1)
        self.assertEqual(review.product, self.shirt)
        self.assertEqual(review.rating, 4)
        self.assertEqual(review.comment, "Good quality")

    def test_the_rating_can_be_sent_as_text(self):
        item = self.item_of()
        self.assertEqual(create_review(self.customer, item.pk, "5").rating, 5)

    def test_invalid_ratings_are_refused(self):
        item = self.item_of()
        for rating in [0, 6, -1, "abc", "", None, "3.5"]:
            with self.subTest(rating=rating):
                with self.assertRaises(ReviewError):
                    create_review(self.customer, item.pk, rating)
        self.assertEqual(Review.objects.count(), 0)

    def test_a_comment_is_optional_and_trimmed(self):
        item = self.item_of()
        review = create_review(self.customer, item.pk, 5, "   ")
        self.assertEqual(review.comment, "")

    def test_a_long_comment_is_refused(self):
        item = self.item_of()
        with self.assertRaises(ReviewError):
            create_review(self.customer, item.pk, 5, "x" * 1001)
        self.assertEqual(Review.objects.count(), 0)

    def test_exactly_1000_characters_is_allowed(self):
        item = self.item_of()
        review = create_review(self.customer, item.pk, 5, "x" * 1000)
        self.assertEqual(len(review.comment), 1000)

    def test_a_second_review_for_the_same_item_is_refused(self):
        item = self.item_of()
        create_review(self.customer, item.pk, 5)
        with self.assertRaises(ReviewError):
            create_review(self.customer, item.pk, 1)
        self.assertEqual(Review.objects.count(), 1)

    def test_an_order_that_is_not_completed_cannot_be_reviewed(self):
        item = self.item_of(status=Order.Status.SHIPPED)
        with self.assertRaises(ReviewError):
            create_review(self.customer, item.pk, 5)
        self.assertEqual(Review.objects.count(), 0)

    def test_another_customers_item_cannot_be_reviewed(self):
        item = self.item_of()
        with self.assertRaises(ReviewError):
            create_review(self.other_customer, item.pk, 5)
        self.assertEqual(Review.objects.count(), 0)

    def test_an_unknown_item_is_refused(self):
        with self.assertRaises(ReviewError):
            create_review(self.customer, 999999, 5)

    def test_an_item_whose_product_was_deleted_can_still_be_reviewed(self):
        item = self.item_of(product=self.shirt)
        self.shirt.delete()
        review = create_review(self.customer, item.pk, 4)
        self.assertIsNone(review.product)
        self.assertEqual(review.shop, self.shop1)


class RatingStatisticsTests(ReviewTestBase):
    def test_a_shop_without_reviews_has_no_average(self):
        summary = shop_rating_summary(self.shop1)
        self.assertEqual(summary, {"average": None, "count": 0})

    def test_the_average_and_count_of_a_shop(self):
        for rating in [5, 4, 4]:
            self.make_review(self.item_of(), rating=rating)
        summary = shop_rating_summary(self.shop1)
        self.assertEqual(summary["count"], 3)
        self.assertEqual(summary["average"], 4.3)  # 13 / 3 = 4.33, shown with one decimal

    def test_hidden_reviews_are_not_counted(self):
        self.make_review(self.item_of(), rating=5)
        self.make_review(self.item_of(), rating=1, visible=False)
        summary = shop_rating_summary(self.shop1)
        self.assertEqual(summary["count"], 1)
        self.assertEqual(summary["average"], 5.0)

    def test_reviews_of_another_shop_are_not_counted(self):
        self.make_review(self.item_of(self.shop1), rating=5)
        self.make_review(self.item_of(self.shop2, customer=self.other_customer), rating=2)
        self.assertEqual(shop_rating_summary(self.shop1)["count"], 1)
        self.assertEqual(shop_rating_summary(self.shop2)["average"], 2.0)

    def test_the_average_and_count_of_a_product(self):
        self.make_review(self.item_of(product=self.shirt), rating=5)
        self.make_review(self.item_of(product=self.shirt), rating=3)
        self.make_review(self.item_of(product=self.novel), rating=1)
        summary = product_rating_summary(self.shirt)
        self.assertEqual(summary["count"], 2)
        self.assertEqual(summary["average"], 4.0)

    def test_star_distribution_counts_every_star(self):
        for rating in [5, 5, 4, 1]:
            self.make_review(self.item_of(), rating=rating)
        self.make_review(self.item_of(), rating=3, visible=False)
        distribution = star_distribution(Review.objects.filter(shop=self.shop1))
        self.assertEqual(distribution, {5: 2, 4: 1, 3: 0, 2: 0, 1: 1})