from datetime import timedelta
from decimal import Decimal

from django import forms
from django.contrib.auth import get_user_model
from django.db import connection
from django.template import Context, Template
from django.test import Client, RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from catalog.models import Category, Product
from shops.models import Shop

from . import moderation
from .models import AuditLog, ProductModeration

User = get_user_model()
PASSWORD = "StrongPass#2026"
Reason = ProductModeration.Reason
State = ProductModeration.State


class ModerationTestBase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username="mod_admin", password=PASSWORD, role="admin")
        self.seller = User.objects.create_user(username="mod_seller", password=PASSWORD, role="seller")
        self.other_seller = User.objects.create_user(username="mod_other_seller", password=PASSWORD, role="seller")
        self.customer = User.objects.create_user(username="mod_customer", password=PASSWORD, role="customer")
        self.shop = Shop.objects.create(owner=self.seller, name="Rahim Fashion", is_published=True)
        self.shop2 = Shop.objects.create(owner=self.seller, name="Rahim Electronics", is_published=True)
        self.foreign_shop = Shop.objects.create(owner=self.other_seller, name="Karim Books", is_published=True)
        self.fashion = Category.objects.create(name="Fashion")
        self.gadgets = Category.objects.create(name="Gadgets")
        self.shirt = self.product(self.shop, "Blue Shirt", "450.00", category=self.fashion)
        self.phone = self.product(self.shop2, "Smart Phone", "12000.00", category=self.gadgets)
        self.draft = self.product(self.shop, "Draft Hat", "99.00", published=False)
        self.novel = self.product(self.foreign_shop, "Story Novel", "300.00")

    def product(self, shop, name, price, category=None, published=True):
        return Product.objects.create(
            shop=shop, name=name, price=Decimal(price), category=category, stock=5, is_published=published
        )

    def login(self, user):
        self.client.logout()
        self.assertTrue(self.client.login(username=user.username, password=PASSWORD))

    def fresh(self, product):
        return Product.objects.get(pk=product.pk)

    def disable(self, product, reason=Reason.PROHIBITED, note="", state=State.DISABLED):
        return moderation.restrict_product(self.admin, product, state, reason, note)


class ServiceTests(ModerationTestBase):
    def test_disabling_hides_the_product_and_writes_the_audit_log(self):
        row = self.disable(self.shirt, Reason.PROHIBITED, "Sells fireworks")
        self.assertFalse(self.fresh(self.shirt).is_published)
        self.assertEqual((row.state, row.reason, row.note, row.was_published), ("disabled", "prohibited", "Sells fireworks", True))
        self.assertEqual(row.moderated_by_name, "mod_admin")

        entry = AuditLog.objects.get(action="product.disable")
        self.assertEqual((entry.actor_name, entry.target_type, entry.target_id), ("mod_admin", "catalog.product", self.shirt.pk))
        for text in ("Prohibited item", "Sells fireworks", "Rahim Fashion", "mod_seller"):
            self.assertIn(text, entry.details)

    def test_removing_is_a_stronger_state_with_its_own_audit_action(self):
        row = self.disable(self.shirt, Reason.COUNTERFEIT, state=State.REMOVED)
        self.assertEqual(row.state, "removed")
        self.assertFalse(self.fresh(self.shirt).is_published)
        self.assertTrue(AuditLog.objects.filter(action="product.remove").exists())

    def test_changing_the_decision_keeps_one_row_and_the_original_published_state(self):
        self.disable(self.shirt, Reason.RESTRICTED)
        self.disable(self.shirt, Reason.COUNTERFEIT, "Fake brand", state=State.REMOVED)
        self.assertEqual(ProductModeration.objects.filter(product=self.shirt).count(), 1)
        row = ProductModeration.objects.get(product=self.shirt)
        self.assertEqual((row.state, row.reason, row.was_published), ("removed", "counterfeit", True))

    def test_enabling_puts_a_published_product_back_as_published(self):
        self.disable(self.shirt)
        moderation.lift_restriction(self.admin, self.shirt)
        self.assertTrue(self.fresh(self.shirt).is_published)
        self.assertFalse(ProductModeration.objects.exists())
        self.assertTrue(AuditLog.objects.filter(action="product.enable").exists())

    def test_a_draft_stays_a_draft_after_it_is_enabled(self):
        self.disable(self.draft)
        self.assertFalse(ProductModeration.objects.get(product=self.draft).was_published)
        moderation.lift_restriction(self.admin, self.draft)
        self.assertFalse(self.fresh(self.draft).is_published)
        self.assertIn("draft", AuditLog.objects.get(action="product.enable").details)

    def test_restoring_a_removed_product_has_its_own_audit_action(self):
        self.disable(self.shirt, state=State.REMOVED)
        moderation.lift_restriction(self.admin, self.shirt)
        self.assertTrue(AuditLog.objects.filter(action="product.restore").exists())
        self.assertTrue(self.fresh(self.shirt).is_published)

    def test_bad_decisions_are_refused_and_change_nothing(self):
        bad = [
            ("sleeping", Reason.PROHIBITED, ""),
            (State.DISABLED, "because", ""),
            (State.DISABLED, "", ""),
            (State.DISABLED, Reason.OTHER, ""),
            (State.DISABLED, Reason.OTHER, "no"),
            (State.DISABLED, Reason.PROHIBITED, "x" * 501),
        ]
        for state, reason, note in bad:
            with self.subTest(state=state, reason=reason, note=note[:10]):
                with self.assertRaises(moderation.ModerationError):
                    moderation.restrict_product(self.admin, self.shirt, state, reason, note)
        self.assertTrue(self.fresh(self.shirt).is_published)
        self.assertFalse(ProductModeration.objects.exists())
        self.assertFalse(AuditLog.objects.filter(action__startswith="product.").exists())

    def test_other_is_fine_with_a_real_note(self):
        self.disable(self.shirt, Reason.OTHER, "Photo shows a person")
        self.assertEqual(ProductModeration.objects.get().note, "Photo shows a person")

    def test_enabling_a_product_that_is_not_restricted_is_refused(self):
        with self.assertRaises(moderation.ModerationError):
            moderation.lift_restriction(self.admin, self.shirt)


class SafetyHookTests(ModerationTestBase):
    """The seller must not be able to publish a product again, however they try."""

    def test_saving_a_restricted_product_as_published_keeps_it_hidden(self):
        self.disable(self.shirt)
        product = self.fresh(self.shirt)
        product.is_published = True
        product.save()
        self.assertFalse(self.fresh(self.shirt).is_published)

    def test_the_product_form_cannot_publish_it_either(self):
        class SellerProductForm(forms.ModelForm):
            class Meta:
                model = Product
                fields = ("name", "price", "is_published")

        self.disable(self.shirt)
        form = SellerProductForm(
            {"name": "Blue Shirt", "price": "450.00", "is_published": "on"}, instance=self.fresh(self.shirt)
        )
        self.assertTrue(form.is_valid())
        form.save()
        self.assertFalse(self.fresh(self.shirt).is_published)

    def test_saving_only_the_published_flag_is_caught_too(self):
        self.disable(self.shirt, state=State.REMOVED)
        product = self.fresh(self.shirt)
        product.is_published = True
        product.save(update_fields=["is_published"])
        self.assertFalse(self.fresh(self.shirt).is_published)

    def test_other_changes_to_a_restricted_product_are_allowed(self):
        self.disable(self.shirt)
        product = self.fresh(self.shirt)
        product.name, product.price = "Blue Shirt, corrected", Decimal("400.00")
        product.save()
        self.assertEqual(self.fresh(self.shirt).name, "Blue Shirt, corrected")

    def test_after_enabling_the_seller_can_publish_again(self):
        self.disable(self.draft)
        moderation.lift_restriction(self.admin, self.draft)
        product = self.fresh(self.draft)
        product.is_published = True
        product.save()
        self.assertTrue(self.fresh(self.draft).is_published)

    def test_other_products_and_new_products_are_not_affected(self):
        self.disable(self.shirt)
        other = self.fresh(self.phone)
        other.is_published = False
        other.save()
        other.is_published = True
        other.save()
        self.assertTrue(self.fresh(self.phone).is_published)
        self.assertTrue(self.product(self.shop, "Brand new", "10.00").is_published)

    def test_deleting_a_product_removes_its_row_but_the_history_stays(self):
        self.disable(self.shirt)
        product_id = self.shirt.pk
        self.shirt.delete()
        self.assertFalse(ProductModeration.objects.exists())
        self.assertTrue(AuditLog.objects.filter(action="product.disable", target_id=product_id).exists())


class PublicEffectTests(ModerationTestBase):
    """The public pages need no change: they all show only published products."""

    def test_a_disabled_product_disappears_everywhere_and_comes_back(self):
        listing, search, detail = reverse("marketplace:product_list"), reverse("marketplace:search"), reverse("marketplace:product_detail", args=[self.shirt.slug])
        self.assertContains(self.client.get(listing), "Blue Shirt")
        self.assertContains(self.client.get(search, {"q": "Shirt"}), "Blue Shirt")
        self.assertEqual(self.client.get(detail).status_code, 200)

        self.disable(self.shirt)
        self.assertNotContains(self.client.get(listing), "Blue Shirt")
        self.assertNotContains(self.client.get(search, {"q": "Shirt"}), "Blue Shirt")
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertContains(self.client.get(listing), "Smart Phone")  # other products are untouched

        moderation.lift_restriction(self.admin, self.shirt)
        self.assertContains(self.client.get(listing), "Blue Shirt")
        self.assertEqual(self.client.get(detail).status_code, 200)


class ProductListPageTests(ModerationTestBase):
    def setUp(self):
        super().setUp()
        self.login(self.admin)
        self.url = reverse("panel:product_list")
        self.disable(self.phone, Reason.RESTRICTED)
        self.disable(self.novel, Reason.COUNTERFEIT, state=State.REMOVED)

    def names(self, **params):
        response = self.client.get(self.url, params)
        self.assertEqual(response.status_code, 200)
        return [product.name for product in response.context["page"].object_list]

    def test_the_admin_sees_every_product_of_every_shop(self):
        self.assertEqual(set(self.names()), {"Blue Shirt", "Smart Phone", "Draft Hat", "Story Novel"})

    def test_the_counters(self):
        counts = self.client.get(self.url).context["counts"]
        self.assertEqual(counts, {"all": 4, "disabled": 1, "removed": 1})

    def test_search_finds_product_names_and_shop_names(self):
        self.assertEqual(self.names(q="shirt"), ["Blue Shirt"])
        self.assertEqual(set(self.names(q="rahim")), {"Blue Shirt", "Smart Phone", "Draft Hat"})
        self.assertEqual(self.names(q="nothing like this"), [])

    def test_filter_by_shop_and_category(self):
        self.assertEqual(set(self.names(shop=self.shop.pk)), {"Blue Shirt", "Draft Hat"})
        self.assertEqual(self.names(category=self.gadgets.pk), ["Smart Phone"])

    def test_filter_by_status(self):
        self.assertEqual(self.names(status="published"), ["Blue Shirt"])
        self.assertEqual(self.names(status="draft"), ["Draft Hat"])
        self.assertEqual(self.names(status="disabled"), ["Smart Phone"])
        self.assertEqual(self.names(status="removed"), ["Story Novel"])

    def test_filter_by_price(self):
        self.assertEqual(set(self.names(min="100", max="1000")), {"Blue Shirt", "Story Novel"})
        self.assertEqual(self.names(min="10000"), ["Smart Phone"])

    def test_sorting(self):
        self.assertEqual(self.names(sort="price_low"), ["Draft Hat", "Story Novel", "Blue Shirt", "Smart Phone"])
        self.assertEqual(self.names(sort="price_high")[0], "Smart Phone")
        self.assertEqual(self.names(sort="name"), ["Blue Shirt", "Draft Hat", "Smart Phone", "Story Novel"])

    def test_nonsense_in_the_address_bar_is_ignored(self):
        junk = {"shop": "abc", "category": "-1", "min": "abc", "max": "-5", "status": "<script>", "sort": "weird", "page": "x"}
        self.assertEqual(set(self.names(**junk)), {"Blue Shirt", "Smart Phone", "Draft Hat", "Story Novel"})
        self.assertEqual(self.client.get(self.url, {"min": "nan", "max": "inf"}).status_code, 200)
        self.assertEqual(self.client.get(self.url, {"shop": "9" * 40}).status_code, 200)

    def test_pages_of_25_keep_the_filters(self):
        for number in range(30):
            self.product(self.shop, f"Bulk item {number}", "10.00")
        first = self.client.get(self.url, {"q": "Bulk"})
        self.assertEqual(len(first.context["page"].object_list), 25)
        self.assertContains(first, "q=Bulk&amp;page=2")
        self.assertEqual(len(self.client.get(self.url, {"q": "Bulk", "page": 2}).context["page"].object_list), 5)

    def test_names_are_escaped(self):
        Product.objects.filter(pk=self.shirt.pk).update(name="<script>alert(1)</script>")
        response = self.client.get(self.url)
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")

    def test_the_number_of_queries_does_not_grow_with_the_number_of_products(self):
        def count():
            with CaptureQueriesContext(connection) as queries:
                self.client.get(self.url)
            return len(queries)

        count()
        before = count()
        for number in range(20):
            self.product(self.shop, f"Extra {number}", "10.00", category=self.fashion)
        self.assertEqual(count(), before)


class ProductDetailAndActionTests(ModerationTestBase):
    def setUp(self):
        super().setUp()
        self.login(self.admin)
        self.moderate_url = reverse("panel:product_moderate", args=[self.shirt.pk])
        self.enable_url = reverse("panel:product_enable", args=[self.shirt.pk])

    def decide(self, **data):
        payload = {"action": "disabled", "reason": "prohibited", "note": ""}
        payload.update(data)
        return self.client.post(self.moderate_url, payload)

    def test_the_review_page_shows_the_product_and_its_history(self):
        self.disable(self.shirt, Reason.MISLEADING, "Photo is of another item")
        response = self.client.get(reverse("panel:product_detail", args=[self.shirt.pk]))
        self.assertEqual(response.status_code, 200)
        for text in ("Blue Shirt", "Rahim Fashion", "mod_seller", "Misleading description", "Photo is of another item", "product.disable"):
            self.assertContains(response, text)

    def test_unknown_products_are_not_found(self):
        self.assertEqual(self.client.get(reverse("panel:product_detail", args=[999999])).status_code, 404)
        self.assertEqual(self.client.post(reverse("panel:product_moderate", args=[999999]), {}).status_code, 404)
        self.assertEqual(self.client.post(reverse("panel:product_enable", args=[999999])).status_code, 404)

    def test_disabling_through_the_form(self):
        response = self.decide(note="Please remove the fireworks")
        self.assertRedirects(response, reverse("panel:product_detail", args=[self.shirt.pk]), fetch_redirect_response=False)
        row = ProductModeration.objects.get(product=self.shirt)
        self.assertEqual((row.state, row.reason, row.note), ("disabled", "prohibited", "Please remove the fireworks"))
        self.assertFalse(self.fresh(self.shirt).is_published)
        self.assertContains(self.client.get(response.url), "was disabled")

    def test_removing_through_the_form(self):
        self.decide(action="removed", reason="inappropriate")
        self.assertEqual(ProductModeration.objects.get().state, "removed")

    def test_an_incomplete_form_changes_nothing_and_shows_what_is_missing(self):
        for data, text in [
            ({"reason": ""}, "Choose a reason"),
            ({"action": ""}, "Choose whether to disable or remove"),
            ({"action": "banish"}, "Select a valid choice"),
            ({"reason": "other", "note": ""}, "Please describe the reason"),
            ({"note": "x" * 501}, "at most 500"),
        ]:
            with self.subTest(data=data):
                response = self.decide(**data)
                self.assertEqual(response.status_code, 400)
                self.assertContains(response, text, status_code=400)
        self.assertTrue(self.fresh(self.shirt).is_published)
        self.assertFalse(ProductModeration.objects.exists())

    def test_enabling_through_the_button(self):
        self.disable(self.shirt)
        response = self.client.post(self.enable_url)
        self.assertRedirects(response, reverse("panel:product_detail", args=[self.shirt.pk]))
        self.assertTrue(self.fresh(self.shirt).is_published)
        self.assertFalse(ProductModeration.objects.exists())

    def test_enabling_a_product_that_is_fine_shows_a_message(self):
        response = self.client.post(self.enable_url, follow=True)
        self.assertContains(response, "not disabled or removed")

    def test_actions_need_a_post_request(self):
        self.assertEqual(self.client.get(self.moderate_url).status_code, 405)
        self.assertEqual(self.client.get(self.enable_url).status_code, 405)

    def test_actions_without_a_csrf_token_are_refused(self):
        strict = Client(enforce_csrf_checks=True)
        strict.login(username="mod_admin", password=PASSWORD)
        self.assertEqual(strict.post(self.moderate_url, {"action": "disabled", "reason": "prohibited"}).status_code, 403)
        self.assertTrue(self.fresh(self.shirt).is_published)

    def test_text_from_sellers_and_admins_is_escaped(self):
        Product.objects.filter(pk=self.shirt.pk).update(description="<b>bold</b>")
        self.disable(self.shirt, Reason.OTHER, "<script>alert(1)</script>")
        response = self.client.get(reverse("panel:product_detail", args=[self.shirt.pk]))
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertNotContains(response, "<b>bold</b>")

    def test_only_administrators_may_use_the_pages(self):
        urls = [
            ("get", reverse("panel:product_list")),
            ("get", reverse("panel:product_detail", args=[self.shirt.pk])),
            ("post", self.moderate_url),
            ("post", self.enable_url),
        ]
        self.client.logout()
        for method, url in urls:
            self.assertEqual(getattr(self.client, method)(url, {}).status_code, 302)
        for user in (self.seller, self.customer):
            self.login(user)
            for method, url in urls:
                with self.subTest(user=user.username, url=url):
                    self.assertEqual(getattr(self.client, method)(url, {"action": "removed", "reason": "prohibited"}).status_code, 403)
        self.assertTrue(self.fresh(self.shirt).is_published)
        self.assertFalse(ProductModeration.objects.exists())

    def test_the_sidebar_has_the_products_link(self):
        self.assertContains(self.client.get(reverse("panel:dashboard")), reverse("panel:product_list"))


class SellerSideTests(ModerationTestBase):
    def setUp(self):
        super().setUp()
        self.disable(self.shirt, Reason.PROHIBITED, "Sells fireworks")
        self.disable(self.phone, Reason.COUNTERFEIT, state=State.REMOVED)  # a different business of the same seller
        self.disable(self.novel, Reason.RESTRICTED)  # another seller's product
        self.url = reverse("moderation:notices")

    def render(self, template, user, **extra):
        request = RequestFactory().get("/")
        request.user = user
        return Template(template).render(Context({"request": request, **extra}))

    def test_the_notices_page_lists_only_own_products_of_every_business(self):
        self.login(self.seller)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "seller/base_seller.html")
        for text in ("Blue Shirt", "Smart Phone", "Sells fireworks", "Prohibited item", "Counterfeit or fake", "Rahim Electronics"):
            self.assertContains(response, text)
        self.assertNotContains(response, "Story Novel")

    def test_a_seller_without_notices_sees_good_news(self):
        self.login(self.other_seller)
        self.assertContains(self.client.get(self.url), "Story Novel")  # their own restricted product
        ProductModeration.objects.filter(product=self.novel).delete()
        self.assertContains(self.client.get(self.url), "None of your products is switched off")

    def test_customers_and_visitors_cannot_open_the_notices(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.login(self.customer)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.login(self.admin)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_the_alert_counts_all_businesses_of_the_seller_only(self):
        html = self.render("{% load moderation_tags %}{% moderation_alert %}", self.seller)
        self.assertIn("<strong>2</strong>", html)
        self.assertIn(self.url, html)
        other = self.render("{% load moderation_tags %}{% moderation_alert %}", self.other_seller)
        self.assertIn("<strong>1</strong>", other)

    def test_the_alert_is_silent_when_there_is_nothing_to_say(self):
        ProductModeration.objects.all().delete()
        for user in (self.seller, self.customer, self.admin):
            with self.subTest(user=user.username):
                self.assertEqual(self.render("{% load moderation_tags %}{% moderation_alert %}", user).strip(), "")

    def test_the_product_notice_shows_the_reason(self):
        html = self.render("{% load moderation_tags %}{% moderation_notice product %}", self.seller, product=self.shirt)
        for text in ("disabled by the marketplace administrator", "Prohibited item", "Sells fireworks", "cannot publish"):
            self.assertIn(text, html)
        self.assertIn("removed by the marketplace administrator", self.render(
            "{% load moderation_tags %}{% moderation_notice product %}", self.seller, product=self.phone))

    def test_the_product_notice_is_empty_for_normal_new_and_missing_products(self):
        for index, product in enumerate((self.draft, None, Product())):
            with self.subTest(case=index):
                self.assertEqual(self.render("{% load moderation_tags %}{% moderation_notice product %}", self.seller, product=product).strip(), "")