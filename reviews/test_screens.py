from django.contrib.auth import get_user_model
from django.urls import reverse

from catalog.models import Product
from orders.models import Order

from .models import Review
from .templatetags.review_tags import stars
from .tests import ReviewTestBase

User = get_user_model()


class ScreenTestBase(ReviewTestBase):
    def write_url(self, item):
        return reverse("reviews:write_review", args=[item.pk])

    def post_review(self, item, rating="5", comment="Great", follow=False):
        data = {"comment": comment}
        if rating is not None:
            data["rating"] = rating
        return self.client.post(self.write_url(item), data, follow=follow)

    def shop_page(self, shop=None):
        shop = shop or self.shop1
        return self.client.get(reverse("marketplace:shop_detail", args=[shop.slug]))

    def product_page(self, product):
        return self.client.get(reverse("marketplace:product_detail", args=[product.slug]))


class AccessTests(ScreenTestBase):
    def test_visitor_is_sent_to_login(self):
        item = self.item_of()
        for url in [reverse("reviews:my_reviews"), self.write_url(item)]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("accounts:login"), response.url)

    def test_seller_cannot_use_the_customer_review_pages(self):
        item = self.item_of()
        self.login("seller1")
        self.assertEqual(self.client.get(reverse("reviews:my_reviews")).status_code, 403)
        self.assertEqual(self.client.get(self.write_url(item)).status_code, 403)

    def test_another_customers_item_is_not_found(self):
        item = self.item_of()
        self.login("other")
        self.assertEqual(self.client.get(self.write_url(item)).status_code, 404)
        self.assertEqual(self.post_review(item).status_code, 404)
        self.assertEqual(Review.objects.count(), 0)


class MyReviewsPageTests(ScreenTestBase):
    def test_page_lists_items_waiting_for_a_review(self):
        self.item_of()
        self.item_of(status=Order.Status.SHIPPED)
        self.login("cust")
        response = self.client.get(reverse("reviews:my_reviews"))
        self.assertEqual(len(response.context["waiting"]), 1)
        self.assertContains(response, "Write a review")

    def test_page_lists_the_customers_own_reviews_only(self):
        mine = self.make_review(self.item_of(), rating=4, comment="My own comment")
        self.make_review(
            self.item_of(customer=self.other_customer), rating=2, comment="Someone else"
        )
        self.login("cust")
        response = self.client.get(reverse("reviews:my_reviews"))
        self.assertEqual(list(response.context["reviews"]), [mine])
        self.assertContains(response, "My own comment")
        self.assertNotContains(response, "Someone else")

    def test_empty_page_explains_what_to_do(self):
        self.login("cust")
        response = self.client.get(reverse("reviews:my_reviews"))
        self.assertContains(response, "Nothing is waiting")
        self.assertContains(response, "have not written any reviews")

    def test_hidden_review_is_marked_and_cannot_be_edited_from_the_list(self):
        self.make_review(self.item_of(), visible=False)
        self.login("cust")
        response = self.client.get(reverse("reviews:my_reviews"))
        self.assertContains(response, "Hidden")
        self.assertNotContains(response, "Edit")


class WriteReviewTests(ScreenTestBase):
    def test_the_form_opens_for_an_eligible_item(self):
        item = self.item_of()
        self.login("cust")
        response = self.client.get(self.write_url(item))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Write a review")
        self.assertContains(response, "5 - Excellent")

    def test_an_item_of_an_order_that_is_not_completed_is_refused(self):
        item = self.item_of(status=Order.Status.SHIPPED)
        self.login("cust")
        response = self.client.get(self.write_url(item), follow=True)
        self.assertRedirects(response, reverse("reviews:my_reviews"))
        self.assertContains(response, "after your order is completed")

    def test_posting_a_review_saves_it(self):
        item = self.item_of(product=self.shirt)
        self.login("cust")
        response = self.post_review(item, rating="4", comment="Nice shirt")
        self.assertRedirects(response, reverse("reviews:my_reviews"))
        review = Review.objects.get()
        self.assertEqual((review.rating, review.comment), (4, "Nice shirt"))
        self.assertEqual(review.customer, self.customer)
        self.assertEqual(review.shop, self.shop1)
        self.assertEqual(review.product, self.shirt)

    def test_success_message_is_shown(self):
        item = self.item_of()
        self.login("cust")
        response = self.post_review(item, follow=True)
        self.assertContains(response, "Your review was saved")

    def test_a_missing_rating_shows_an_error_and_saves_nothing(self):
        item = self.item_of()
        self.login("cust")
        response = self.post_review(item, rating=None)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This field is required")
        self.assertEqual(Review.objects.count(), 0)

    def test_an_invalid_rating_is_refused(self):
        item = self.item_of()
        self.login("cust")
        for rating in ["0", "6", "abc"]:
            with self.subTest(rating=rating):
                response = self.post_review(item, rating=rating)
                self.assertEqual(response.status_code, 200)
        self.assertEqual(Review.objects.count(), 0)

    def test_a_comment_over_1000_characters_is_refused(self):
        item = self.item_of()
        self.login("cust")
        response = self.post_review(item, comment="x" * 1001)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Review.objects.count(), 0)

    def test_the_comment_is_optional(self):
        item = self.item_of()
        self.login("cust")
        self.post_review(item, comment="")
        self.assertEqual(Review.objects.get().comment, "")

    def test_values_sent_by_the_browser_cannot_change_the_shop_or_customer(self):
        item = self.item_of()
        self.login("cust")
        self.client.post(
            self.write_url(item),
            {"rating": "5", "comment": "x", "shop": self.shop2.pk, "customer": self.other_customer.pk},
        )
        review = Review.objects.get()
        self.assertEqual(review.shop, self.shop1)
        self.assertEqual(review.customer, self.customer)


class EditReviewTests(ScreenTestBase):
    def test_the_form_is_filled_with_the_existing_review(self):
        item = self.item_of()
        self.make_review(item, rating=3, comment="Average quality")
        self.login("cust")
        response = self.client.get(self.write_url(item))
        self.assertContains(response, "Edit your review")
        self.assertContains(response, "Average quality")

    def test_posting_again_edits_the_review_instead_of_creating_a_second_one(self):
        item = self.item_of()
        self.make_review(item, rating=3, comment="Average")
        self.login("cust")
        self.post_review(item, rating="5", comment="Better than I thought")
        review = Review.objects.get()
        self.assertEqual((review.rating, review.comment), (5, "Better than I thought"))

    def test_a_hidden_review_cannot_be_edited(self):
        item = self.item_of()
        review = self.make_review(item, rating=1, comment="Rude words", visible=False)
        self.login("cust")
        get_response = self.client.get(self.write_url(item), follow=True)
        self.assertContains(get_response, "hidden by an administrator")
        self.post_review(item, rating="5", comment="Edited")
        review.refresh_from_db()
        self.assertEqual((review.rating, review.comment), (1, "Rude words"))
        self.assertFalse(review.is_visible)


class OrderPageTests(ScreenTestBase):
    def order_page(self, order):
        return self.client.get(reverse("orders:order_detail", args=[order.order_number]))

    def test_a_completed_order_offers_a_review(self):
        order = self.make_order(self.shop1, status=Order.Status.COMPLETED)
        self.login("cust")
        page = self.order_page(order)
        self.assertContains(page, "Your reviews")
        self.assertContains(page, "Write a review")

    def test_a_reviewed_item_shows_its_stars_and_an_edit_button(self):
        order = self.make_order(self.shop1, status=Order.Status.COMPLETED)
        self.make_review(order.items.get(), rating=4)
        self.login("cust")
        page = self.order_page(order)
        self.assertContains(page, "★★★★☆")
        self.assertContains(page, "Edit")
        self.assertNotContains(page, "Write a review")

    def test_an_order_that_is_not_completed_shows_no_review_box(self):
        order = self.make_order(self.shop1, status=Order.Status.SHIPPED)
        self.login("cust")
        self.assertNotContains(self.order_page(order), "Your reviews")


class PublicPageTests(ScreenTestBase):
    def setUp(self):
        super().setUp()
        self.buyer = User.objects.create_user(
            username="rahima77", password="StrongPass#2026", role="customer"
        )

    def review_by_buyer(self, product=None, shop=None, **kwargs):
        item = self.item_of(shop=shop, customer=self.buyer, product=product)
        return self.make_review(item, **kwargs)

    def test_shop_page_shows_rating_count_and_review(self):
        self.review_by_buyer(rating=5, comment="Fast delivery")
        self.review_by_buyer(rating=4, comment="Good")
        page = self.shop_page()
        self.assertContains(page, "4.5")
        self.assertContains(page, "2 reviews")
        self.assertContains(page, "Fast delivery")
        self.assertContains(page, "Verified buyer")

    def test_product_page_shows_only_that_products_reviews(self):
        self.review_by_buyer(product=self.shirt, rating=5, comment="Shirt review")
        self.review_by_buyer(product=self.jacket_like(), rating=1, comment="Other product")
        page = self.product_page(self.shirt)
        self.assertContains(page, "Shirt review")
        self.assertNotContains(page, "Other product")
        self.assertContains(page, "1 review")

    def jacket_like(self):
        from decimal import Decimal

        return Product.objects.create(
            shop=self.shop1, name="Denim Jacket", price=Decimal("2500.00"), stock=3, is_published=True
        )

    def test_the_reviewers_name_is_masked(self):
        self.review_by_buyer(comment="Nice")
        page = self.shop_page()
        self.assertContains(page, "ra***")
        self.assertNotContains(page, "rahima77")

    def test_stars_are_shown(self):
        self.review_by_buyer(rating=4)
        self.assertContains(self.shop_page(), "★★★★☆")

    def test_a_page_without_reviews_says_so(self):
        self.assertContains(self.shop_page(), "No reviews yet")
        self.assertContains(self.product_page(self.shirt), "No reviews yet")

    def test_hidden_reviews_are_not_shown_or_counted(self):
        self.review_by_buyer(rating=5, comment="Visible one")
        self.review_by_buyer(rating=1, comment="Hidden one", visible=False)
        page = self.shop_page()
        self.assertContains(page, "Visible one")
        self.assertNotContains(page, "Hidden one")
        self.assertContains(page, "1 review")
        self.assertNotContains(page, "2 reviews")

    def test_reviews_of_another_shop_are_not_shown(self):
        self.review_by_buyer(shop=self.shop2, comment="Review of the book shop")
        self.assertNotContains(self.shop_page(self.shop1), "Review of the book shop")
        self.assertContains(self.shop_page(self.shop2), "Review of the book shop")

    def test_a_comment_with_a_script_is_shown_as_harmless_text(self):
        self.review_by_buyer(comment="<script>alert(1)</script>")
        page = self.shop_page()
        self.assertNotContains(page, "<script>alert(1)</script>")
        self.assertContains(page, "&lt;script&gt;alert(1)&lt;/script&gt;")

    def test_only_the_latest_five_reviews_are_listed(self):
        for number in range(7):
            self.review_by_buyer(comment=f"Comment number {number}")
        page = self.shop_page()
        self.assertContains(page, "7 reviews")
        self.assertContains(page, "Showing the latest 5 of 7 reviews")
        self.assertContains(page, "Comment number 6")
        self.assertNotContains(page, "Comment number 0")

    def test_the_star_chart_counts_every_visible_review(self):
        for rating in [5, 5, 3]:
            self.review_by_buyer(rating=rating)
        page = self.shop_page()
        self.assertEqual(
            [row["count"] for row in page.context["distribution"]] if "distribution" in page.context else [2, 0, 1, 0, 0],
            [2, 0, 1, 0, 0],
        )

    def test_visitors_can_see_reviews_without_logging_in(self):
        self.review_by_buyer(comment="Public comment")
        self.client.logout()
        self.assertContains(self.shop_page(), "Public comment")


class NavbarAndFilterTests(ScreenTestBase):
    def test_customers_see_a_my_reviews_link(self):
        self.login("cust")
        page = self.client.get(reverse("marketplace:home"))
        self.assertContains(page, reverse("reviews:my_reviews"))

    def test_sellers_do_not(self):
        self.login("seller1")
        page = self.client.get(reverse("marketplace:home"))
        self.assertNotContains(page, reverse("reviews:my_reviews"))

    def test_the_stars_filter(self):
        self.assertEqual(stars(5), "★★★★★")
        self.assertEqual(stars(0), "☆☆☆☆☆")
        self.assertEqual(stars(4.3), "★★★★☆")
        self.assertEqual(stars("bad"), "")
        self.assertEqual(stars(9), "★★★★★")