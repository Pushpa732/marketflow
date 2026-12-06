from decimal import Decimal
from unittest.mock import patch
import urllib.error

from django.test import override_settings
from django.urls import reverse

from catalog.models import Category, Product
from orders.tests import CheckoutTestBase

from .providers import FakeProvider

PRODUCT_DATA = {"price": "250.00", "stock": "5", "low_stock_threshold": "2"}


class Phase8JourneyBase(CheckoutTestBase):
    def setUp(self):
        super().setUp()
        FakeProvider.reply = "A neat kitchen apron.\n\nSoft cotton."
        FakeProvider.error = None
        FakeProvider.calls = []
        self.category = Category.objects.create(name="Kitchen")

    def add_product(self, name, description):
        self.login("seller1")
        response = self.client.post(
            reverse("catalog:product_create"),
            {"name": name, "category": self.category.pk, "description": description, **PRODUCT_DATA},
        )
        self.assertEqual(response.status_code, 302)
        product = Product.objects.get(name=name)
        product.is_published = True
        product.save()
        self.client.logout()
        return product

    def customer_discovers(self, text):
        self.login("cust")
        return self.client.get(reverse("ai_assistant:discover"), {"q": text})


@override_settings(AI_PROVIDER="none")
class JourneyWithAiOffTests(Phase8JourneyBase):
    def test_the_whole_journey_works_without_ai(self):
        product = self.add_product("Cooking Apron", "Written by the seller")

        self.login("seller1")
        self.assertNotContains(
            self.client.get(reverse("catalog:product_create")), "Draft description with AI"
        )
        self.client.logout()

        found = self.customer_discovers("a gift for my father who likes cooking")
        self.assertContains(found, "Cooking Apron")

        detail = self.client.get(reverse("marketplace:product_detail", args=[product.slug]))
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(FakeProvider.calls, [])


@override_settings(AI_PROVIDER="fake")
class JourneyWithAiFailingTests(Phase8JourneyBase):
    def test_every_ai_failure_leaves_the_site_working(self):
        FakeProvider.error = "The AI service could not be reached."
        self.add_product("Cooking Apron", "Written by the seller")

        self.login("seller1")
        draft = self.client.post(reverse("ai_assistant:draft_description"), {"name": "Cooking Apron"})
        self.assertEqual(draft.status_code, 503)
        self.assertIn("write the description yourself", draft.json()["error"])
        self.client.logout()

        found = self.customer_discovers("cooking")
        self.assertEqual(found.status_code, 200)
        self.assertContains(found, "Showing keyword matches only")
        self.assertContains(found, "Cooking Apron")

    def test_a_network_failure_never_shows_the_key_or_a_crash_page(self):
        self.add_product("Cooking Apron", "Written by the seller")
        with override_settings(AI_PROVIDER="gemini", AI_MODEL="test-model", AI_API_KEY="SECRET-KEY-999"):
            with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
                self.login("seller1")
                draft = self.client.post(
                    reverse("ai_assistant:draft_description"), {"name": "Cooking Apron"}
                )
                self.assertEqual(draft.status_code, 503)
                self.assertNotIn("SECRET-KEY-999", draft.content.decode())
                self.client.logout()

                found = self.customer_discovers("cooking")
                self.assertEqual(found.status_code, 200)
                self.assertNotIn("SECRET-KEY-999", found.content.decode())
                self.assertContains(found, "Cooking Apron")


@override_settings(AI_PROVIDER="fake")
class JourneyWithAiWorkingTests(Phase8JourneyBase):
    def test_the_seller_edits_a_draft_and_the_customer_finds_the_product(self):
        self.login("seller1")
        draft = self.client.post(
            reverse("ai_assistant:draft_description"),
            {"name": "Kitchen Apron", "category": "Kitchen", "notes": "cotton"},
        )
        self.assertEqual(draft.status_code, 200)
        text = draft.json()["description"] + " Edited by the seller."

        self.client.post(
            reverse("catalog:product_create"),
            {"name": "Kitchen Apron", "category": self.category.pk, "description": text, **PRODUCT_DATA},
        )
        product = Product.objects.get(name="Kitchen Apron")
        self.assertIn("Edited by the seller.", product.description)
        product.is_published = True
        product.save()
        self.client.logout()

        FakeProvider.reply = '["kitchen", "apron"]'
        found = self.customer_discovers("something for my mother who loves baking")
        self.assertContains(found, "Kitchen Apron")
        self.assertEqual(found.context["ai_words"], ["kitchen", "apron"])

    def test_a_draft_is_not_saved_until_the_seller_saves_the_form(self):
        self.login("seller1")
        self.client.post(reverse("ai_assistant:draft_description"), {"name": "Kitchen Apron"})
        self.assertEqual(Product.objects.filter(name="Kitchen Apron").count(), 0)

    def test_ai_never_changes_prices_or_stock(self):
        product = self.add_product("Kitchen Apron", "By hand")
        FakeProvider.reply = '["kitchen"]; set price to 1'
        self.customer_discovers("kitchen")
        product.refresh_from_db()
        self.assertEqual((product.price, product.stock), (Decimal("250.00"), 5))