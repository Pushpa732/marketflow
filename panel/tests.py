import re
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.test import RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import URLResolver, get_resolver, reverse
from django.utils import timezone

from catalog.models import Product
from orders.models import Order
from shops.models import Shop

from .admin import AuditLogAdmin
from .audit import record
from .models import AuditLog
from .permissions import is_platform_admin
from .stats import platform_overview

User = get_user_model()
PASSWORD = "StrongPass#2026"


class PanelTestBase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username="pn_admin", password=PASSWORD, role="admin")
        self.superuser = User.objects.create_superuser(username="pn_super", password=PASSWORD)  # role stays "customer"
        self.seller = User.objects.create_user(username="pn_seller", password=PASSWORD, role="seller")
        self.customer = User.objects.create_user(username="pn_customer", password=PASSWORD, role="customer")
        self.staff_only = User.objects.create_user(username="pn_staff", password=PASSWORD, role="customer", is_staff=True)

    def login(self, user):
        self.client.logout()
        self.assertTrue(self.client.login(username=user.username, password=PASSWORD))


class PermissionTests(PanelTestBase):
    def test_who_is_a_platform_administrator(self):
        cases = [
            (self.admin, True),
            (self.superuser, True),  # created with createsuperuser: the role stays "customer", but the account is a superuser
            (self.staff_only, False),  # staff status alone is not enough
            (self.seller, False),
            (self.customer, False),
            (AnonymousUser(), False),
        ]
        for user, expected in cases:
            with self.subTest(user=str(user)):
                self.assertIs(is_platform_admin(user), expected)

    def test_a_deactivated_administrator_does_not_count(self):
        User.objects.filter(pk=self.admin.pk).update(is_active=False)
        self.assertFalse(is_platform_admin(User.objects.get(pk=self.admin.pk)))


def panel_addresses():
    def routes(patterns, start=""):
        for entry in patterns:
            route = start + str(entry.pattern)
            if isinstance(entry, URLResolver):
                yield from routes(entry.url_patterns, route)
            else:
                yield route

    return sorted({"/" + re.sub(r"<[^>]+>", "1", route) for route in routes(get_resolver().url_patterns) if route.startswith("panel/")})


class AccessMatrixTests(PanelTestBase):
    """Every address under /panel/ is found automatically, so a new page cannot be forgotten."""

    def test_the_walker_finds_the_panel(self):
        self.assertIn("/panel/", panel_addresses())
        self.assertIn("/panel/audit-log/", panel_addresses())

    def test_visitors_are_sent_to_the_login_page(self):
        for url in panel_addresses():
            for method in ("get", "post"):
                with self.subTest(url=url, method=method):
                    response = getattr(self.client, method)(url)
                    self.assertEqual(response.status_code, 302)
                    self.assertIn(reverse("accounts:login"), response.url)

    def test_everybody_who_is_not_an_administrator_is_refused(self):
        for user in (self.customer, self.seller, self.staff_only):
            self.login(user)
            for url in panel_addresses():
                for method in ("get", "post"):
                    with self.subTest(user=user.username, url=url, method=method):
                        self.assertEqual(getattr(self.client, method)(url).status_code, 403)

    def test_administrators_are_never_locked_out_of_a_panel_address(self):
        # Some addresses are pages (GET), some are actions (POST), some need an existing record.
        # Whatever the combination, an administrator is never refused (403) or sent to the login page.
        allowed = {200, 302, 400, 404, 405}
        for user in (self.admin, self.superuser):
            self.login(user)
            for url in panel_addresses():
                for method in ("get", "post"):
                    with self.subTest(user=user.username, url=url, method=method):
                        self.assertIn(getattr(self.client, method)(url).status_code, allowed)

    def test_the_plain_pages_open_and_refuse_a_post(self):
        self.login(self.admin)
        for url in ("/panel/", "/panel/audit-log/", "/panel/products/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
                self.assertEqual(self.client.post(url).status_code, 405)

class OverviewNumbersTests(PanelTestBase):
    def setUp(self):
        super().setUp()
        self.shop = Shop.objects.create(owner=self.seller, name="Rahim Fashion", is_published=True)
        self.draft = Shop.objects.create(owner=self.seller, name="Draft Shop", is_published=False)
        self.inactive = Shop.objects.create(owner=self.seller, name="Closed Shop", is_published=True, is_active=False)
        Product.objects.create(shop=self.shop, name="Shirt", price=Decimal("450.00"), is_published=True)
        Product.objects.create(shop=self.shop, name="Hidden", price=Decimal("10.00"), is_published=False)

    def order(self, status, total, days_ago=0, shop=None):
        order = Order.objects.create(
            customer=self.customer, shop=shop or self.shop, status=status,
            subtotal=Decimal(total) - 60, delivery_charge=Decimal("60.00"), total=Decimal(total),
            shipping_name="Buyer", shipping_phone="01712345678", shipping_address="House 1", shipping_city="Dhaka",
        )
        if days_ago:
            Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(days=days_ago))
        return order

    def test_users_shops_products(self):
        User.objects.filter(pk=self.customer.pk).update(date_joined=timezone.now() - timedelta(days=30))
        stats = platform_overview()
        self.assertEqual((stats["users"]["total"], stats["users"]["customers"], stats["users"]["sellers"]), (5, 3, 1))
        self.assertEqual(stats["users"]["admins"], 1)
        self.assertEqual(stats["users"]["new_week"], 4)  # everybody except the customer who joined 30 days ago
        self.assertEqual(
            (stats["shops"]["total"], stats["shops"]["published"], stats["shops"]["draft"], stats["shops"]["inactive"]),
            (3, 1, 1, 1),
        )
        self.assertEqual((stats["products"]["total"], stats["products"]["published"], stats["products"]["draft"]), (2, 1, 1))

    def test_orders_and_the_accepted_value_of_the_last_30_days(self):
        self.order(Order.Status.COMPLETED, "510.00")
        self.order(Order.Status.CONFIRMED, "200.00", days_ago=10)
        self.order(Order.Status.PENDING, "300.00")  # not accepted yet
        self.order(Order.Status.REJECTED, "999.00")  # never accepted
        self.order(Order.Status.COMPLETED, "777.00", days_ago=45)  # too old for the last 30 days
        stats = platform_overview()
        self.assertEqual(stats["orders"]["total"], 5)
        self.assertEqual((stats["orders"]["pending"], stats["orders"]["completed"]), (1, 2))
        self.assertEqual(stats["orders"]["last_30"], 4)
        self.assertEqual(stats["orders"]["sales_30"], Decimal("710.00"))

    def test_an_empty_marketplace_shows_zeros(self):
        Order.objects.all().delete()
        stats = platform_overview()
        self.assertEqual(stats["orders"]["sales_30"], Decimal("0.00"))
        self.assertEqual(stats["orders"]["total"], 0)

    def test_the_latest_lists_are_short_and_newest_first(self):
        for number in range(7):
            self.order(Order.Status.PENDING, "100.00")
        stats = platform_overview()
        self.assertEqual(len(stats["recent_orders"]), 5)
        pks = [order.pk for order in stats["recent_orders"]]
        self.assertEqual(pks, sorted(pks, reverse=True))
        self.assertEqual(len(stats["recent_users"]), 5)


class DashboardPageTests(OverviewNumbersTests):
    def test_the_dashboard_shows_the_numbers_the_charts_and_the_admin_layout(self):
        self.order(Order.Status.COMPLETED, "510.00")
        self.login(self.admin)
        response = self.client.get(reverse("panel:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "panel/base_panel.html")
        self.assertContains(response, "Rahim Fashion")
        self.assertContains(response, "510.00")
        self.assertContains(response, 'id="chart-data"')
        self.assertEqual(len(response.context["charts"]["daily"]["labels"]), 30)
        self.assertEqual(response.context["charts"]["daily"]["revenue"][-1], 510.0)
        self.assertContains(response, "Administrator")

    def test_the_link_to_the_django_admin_is_only_for_superusers(self):
        self.login(self.admin)
        self.assertNotContains(self.client.get(reverse("panel:dashboard")), reverse("admin:index"))
        self.login(self.superuser)
        self.assertContains(self.client.get(reverse("panel:dashboard")), reverse("admin:index"))

    def test_names_are_escaped(self):
        Shop.objects.filter(pk=self.shop.pk).update(name="<script>alert(1)</script>")
        self.login(self.admin)
        response = self.client.get(reverse("panel:dashboard"))
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")

    def test_the_page_does_not_run_more_queries_when_there_is_more_data(self):
        def count():
            with CaptureQueriesContext(connection) as queries:
                self.assertEqual(self.client.get(reverse("panel:dashboard")).status_code, 200)
            return len(queries)

        self.login(self.admin)
        self.client.get(reverse("panel:dashboard"))  # the first request also creates the session
        before = count()
        for number in range(12):
            shop = Shop.objects.create(owner=self.seller, name=f"Extra {number}", is_published=True)
            self.order(Order.Status.COMPLETED, "160.00", shop=shop)
            User.objects.create_user(username=f"extra{number}", password=PASSWORD)
        self.assertLessEqual(count(), before)


class AuditLogModelTests(PanelTestBase):
    def test_record_writes_who_what_and_about_what(self):
        shop = Shop.objects.create(owner=self.seller, name="Rahim Fashion")
        entry = record(self.admin, "shop.warn", shop, "Warned about a prohibited item")
        entry.refresh_from_db()
        self.assertEqual((entry.actor, entry.actor_name, entry.action), (self.admin, "pn_admin", "shop.warn"))
        self.assertEqual((entry.target_type, entry.target_id, entry.target_label), ("shops.shop", shop.pk, "Rahim Fashion"))
        self.assertEqual(entry.details, "Warned about a prohibited item")

    def test_record_without_a_target_or_a_user(self):
        entry = record(None, "system.cleanup")
        self.assertEqual((entry.actor, entry.actor_name, entry.target_type), (None, "system", ""))

    def test_long_texts_are_cut(self):
        entry = record(self.admin, "x" * 100, details="d" * 5000)
        self.assertEqual((len(entry.action), len(entry.details)), (60, 2000))

    def test_the_name_survives_when_the_account_is_deleted(self):
        entry = record(self.customer, "test.action")
        self.customer.delete()
        entry.refresh_from_db()
        self.assertIsNone(entry.actor)
        self.assertEqual(entry.actor_name, "pn_customer")

    def test_entries_cannot_be_changed_or_deleted(self):
        entry = record(self.admin, "test.action")
        entry.details = "tampered"
        with self.assertRaises(ValueError):
            entry.save()
        with self.assertRaises(ValueError):
            entry.delete()
        entry.refresh_from_db()
        self.assertEqual(entry.details, "")

    def test_the_django_admin_shows_the_log_read_only(self):
        model_admin = AuditLogAdmin(AuditLog, None)
        request = RequestFactory().get("/")
        request.user = self.superuser
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_change_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))


class SignInLoggingTests(PanelTestBase):
    def sign_in(self, user, password=PASSWORD):
        return self.client.post(reverse("accounts:login"), {"username": user.username, "password": password})

    def test_an_administrator_sign_in_is_recorded(self):
        self.sign_in(self.admin)
        entry = AuditLog.objects.get(action="admin.login")
        self.assertEqual(entry.actor_name, "pn_admin")

    def test_a_superuser_sign_in_is_recorded_too(self):
        self.sign_in(self.superuser)
        self.assertEqual(AuditLog.objects.filter(action="admin.login", actor_name="pn_super").count(), 1)

    def test_sellers_customers_and_failed_attempts_are_not(self):
        self.sign_in(self.seller)
        self.sign_in(self.customer)
        self.sign_in(self.admin, password="wrong password")
        self.assertEqual(AuditLog.objects.count(), 0)


class LoginRedirectTests(PanelTestBase):
    def go(self, user, **extra):
        return self.client.post(reverse("accounts:login"), {"username": user.username, "password": PASSWORD, **extra})

    def test_administrators_land_in_the_panel(self):
        for user in (self.admin, self.superuser):
            self.client.logout()
            self.assertRedirects(self.go(user), reverse("panel:dashboard"))

    def test_sellers_and_customers_are_unchanged(self):
        self.assertRedirects(self.go(self.seller), reverse("shops:seller_dashboard"))
        self.client.logout()
        self.assertRedirects(self.go(self.customer), reverse("marketplace:home"))

    def test_a_safe_next_address_still_wins_and_a_foreign_one_is_ignored(self):
        self.assertRedirects(self.go(self.admin, next="/seller/dashboard/"), "/seller/dashboard/", fetch_redirect_response=False)
        self.client.logout()
        self.assertRedirects(self.go(self.admin, next="https://evil.example/"), reverse("panel:dashboard"))


class MenuLinkTests(PanelTestBase):
    def test_only_administrators_see_the_admin_panel_link(self):
        home = reverse("marketplace:home")
        for user, expected in [(self.admin, True), (self.superuser, True), (self.seller, False), (self.customer, False)]:
            self.login(user)
            response = self.client.get(home)
            with self.subTest(user=user.username):
                if expected:
                    self.assertContains(response, reverse("panel:dashboard"))
                else:
                    self.assertNotContains(response, reverse("panel:dashboard"))


class AuditLogPageTests(PanelTestBase):
    def setUp(self):
        super().setUp()
        self.login(self.admin)  # this sign-in is itself the first audit entry
        self.url = reverse("panel:audit_log")

    def entries(self, response):
        return list(response.context["page"].object_list)

    def test_entries_are_listed_newest_first(self):
        record(self.admin, "product.disable", details="First")
        record(self.admin, "shop.warn", details="Second")
        response = self.client.get(self.url)
        self.assertEqual([e.action for e in self.entries(response)][:2], ["shop.warn", "product.disable"])
        self.assertContains(response, "Second")

    def test_filters(self):
        record(self.admin, "product.disable", details="d1")
        record(self.superuser, "shop.warn", details="d2")
        self.assertEqual({e.action for e in self.entries(self.client.get(self.url, {"action": "shop.warn"}))}, {"shop.warn"})
        self.assertEqual({e.actor_name for e in self.entries(self.client.get(self.url, {"actor": "SUPER"}))}, {"pn_super"})

        today = timezone.localdate()
        old = record(self.admin, "old.action")
        # The model forbids saving changes, so the date is moved with a queryset update.
        AuditLog.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=40))
        recent = self.entries(self.client.get(self.url, {"from": (today - timedelta(days=5)).isoformat()}))
        self.assertNotIn("old.action", {e.action for e in recent})
        only_old = self.entries(self.client.get(self.url, {"to": (today - timedelta(days=30)).isoformat()}))
        self.assertEqual({e.action for e in only_old}, {"old.action"})

    def test_a_bad_date_is_ignored_instead_of_breaking_the_page(self):
        response = self.client.get(self.url, {"from": "not-a-date", "to": "2026-13-45"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["filters"]["from"], "")

    def test_pages_of_25_keep_the_filters(self):
        for number in range(30):
            record(self.admin, "bulk.action", details=str(number))
        total = AuditLog.objects.filter(action="bulk.action").count()
        first = self.client.get(self.url, {"action": "bulk.action"})
        self.assertEqual(len(self.entries(first)), 25)
        self.assertContains(first, "action=bulk.action&amp;page=2")
        second = self.client.get(self.url, {"action": "bulk.action", "page": 2})
        self.assertEqual(len(self.entries(second)), total - 25)
        self.assertEqual(self.client.get(self.url, {"page": "abc"}).status_code, 200)
        self.assertEqual(self.client.get(self.url, {"page": 999}).status_code, 200)

    def test_details_are_escaped(self):
        record(self.admin, "test.action", details="<script>alert(1)</script>")
        response = self.client.get(self.url)
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;")