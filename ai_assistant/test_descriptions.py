from django.test import override_settings
from django.urls import reverse

from catalog.models import Category, Product
from orders.tests import CheckoutTestBase

from .descriptions import clean_description
from .models import AIUsage
from .providers import FakeProvider


@override_settings(AI_PROVIDER="fake", AI_DAILY_LIMIT_PER_USER=3, AI_DAILY_LIMIT_TOTAL=50)
class DraftDescriptionTests(CheckoutTestBase):
    def setUp(self):
        super().setUp()
        FakeProvider.reply = "A soft and comfortable cotton t-shirt.\n\nEasy to wash."
        FakeProvider.error = None
        FakeProvider.calls = []
        self.url = reverse("ai_assistant:draft_description")

    def draft(self, **data):
        payload = {"name": "Blue T-Shirt", "category": "Fashion", "notes": "cotton, machine washable"}
        payload.update(data)
        return self.client.post(self.url, payload)

    def test_a_seller_gets_a_draft(self):
        self.login("seller1")
        response = self.draft()
        self.assertEqual(response.status_code, 200)
        self.assertIn("soft and comfortable", response.json()["description"])

    def test_the_prompt_contains_only_the_product_details(self):
        self.login("seller1")
        self.draft()
        prompt = FakeProvider.calls[0]["prompt"]
        self.assertIn("Blue T-Shirt", prompt)
        self.assertIn("Fashion", prompt)
        self.assertIn("cotton, machine washable", prompt)
        for private in ["seller1", self.shop1.name, "example.com", "01712345678"]:
            self.assertNotIn(private, prompt)
        self.assertIn("Never invent", FakeProvider.calls[0]["system"])

    def test_the_use_is_logged_without_the_text(self):
        self.login("seller1")
        self.draft()
        usage = AIUsage.objects.get()
        self.assertEqual((usage.feature, usage.succeeded), ("description", True))

    def test_html_and_markdown_in_the_answer_are_removed(self):
        FakeProvider.reply = "**Great** <script>alert(1)</script> shirt\n\n\n\n# Title\nSoft."
        self.login("seller1")
        text = self.draft().json()["description"]
        self.assertNotIn("<", text)
        self.assertNotIn("*", text)
        self.assertNotIn("#", text)
        self.assertNotIn("\n\n\n", text)

    def test_a_very_long_answer_is_cut(self):
        FakeProvider.reply = "x" * 5000
        self.login("seller1")
        self.assertEqual(len(self.draft().json()["description"]), 1500)

    def test_bad_input_is_refused_before_the_ai_is_called(self):
        self.login("seller1")
        for data in [{"name": ""}, {"name": "x" * 151}, {"notes": "n" * 301}]:
            with self.subTest(data=data):
                response = self.draft(**data)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.json())
        self.assertEqual(FakeProvider.calls, [])

    def test_a_failing_ai_gives_a_friendly_error_not_a_crash(self):
        FakeProvider.error = "The AI service is busy. Please try again later."
        self.login("seller1")
        response = self.draft()
        self.assertEqual(response.status_code, 503)
        self.assertIn("write the description yourself", response.json()["error"])

    def test_an_empty_answer_is_treated_as_unavailable(self):
        FakeProvider.reply = "   <b></b>   "
        self.login("seller1")
        self.assertEqual(self.draft().status_code, 503)

    def test_the_daily_limit_gives_a_429(self):
        self.login("seller1")
        for _ in range(3):
            self.assertEqual(self.draft().status_code, 200)
        response = self.draft()
        self.assertEqual(response.status_code, 429)
        self.assertIn("all your AI requests", response.json()["error"])

    def test_when_ai_is_off_the_endpoint_says_so(self):
        self.login("seller1")
        with override_settings(AI_PROVIDER="none"):
            self.assertEqual(self.draft().status_code, 503)

    def test_customers_visitors_and_wrong_methods_are_refused(self):
        self.assertEqual(self.draft().status_code, 302)
        self.login("cust")
        self.assertEqual(self.draft().status_code, 403)
        self.client.logout()
        self.login("seller1")
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(FakeProvider.calls, [])

    def test_clean_description_helper(self):
        self.assertEqual(clean_description("<p>Hello</p> *world*"), "Hello world")
        self.assertEqual(clean_description(None), "")


class ProductFormTests(CheckoutTestBase):
    def form_page(self):
        return self.client.get(reverse("catalog:product_create"))

    @override_settings(AI_PROVIDER="fake")
    def test_the_ai_box_appears_when_ai_is_on(self):
        self.login("seller1")
        page = self.form_page()
        self.assertContains(page, "Draft description with AI")
        self.assertContains(page, "check every sentence")

    @override_settings(AI_PROVIDER="none")
    def test_the_ai_box_is_hidden_when_ai_is_off(self):
        self.login("seller1")
        self.assertNotContains(self.form_page(), "Draft description with AI")

    @override_settings(AI_PROVIDER="none")
    def test_products_can_still_be_added_and_edited_without_ai(self):
        category = Category.objects.create(name="Fashion")
        self.login("seller1")
        response = self.client.post(
            reverse("catalog:product_create"),
            {"name": "Plain Cap", "category": category.pk, "description": "Written by hand",
             "price": "200.00", "stock": "5", "low_stock_threshold": "2"},
        )
        self.assertEqual(response.status_code, 302)
        product = Product.objects.get(name="Plain Cap")
        self.assertEqual(product.description, "Written by hand")
        edit = self.client.get(reverse("catalog:product_edit", args=[product.pk]))
        self.assertEqual(edit.status_code, 200)