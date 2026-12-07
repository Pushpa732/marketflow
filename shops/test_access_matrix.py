import re

from django.test import Client, TestCase
from django.urls import URLResolver, get_resolver, reverse

from accounts.models import User
from orders.tests import PASSWORD

from .models import Shop
from .test_businesses import BusinessTestBase


def all_routes(patterns=None, prefix=""):
    """Every address of the website as text, like 'seller/orders/<str:order_number>/'."""
    if patterns is None:
        patterns = get_resolver().url_patterns
    for entry in patterns:
        route = prefix + str(entry.pattern)
        if isinstance(entry, URLResolver):
            yield from all_routes(entry.url_patterns, route)
        else:
            yield route


def concrete(route):
    """Turn a route with <converters> into a real address, using 1 for every value."""
    return "/" + re.sub(r"<[^>]+>", "1", route)


def addresses_starting_with(prefix):
    return sorted({concrete(route) for route in all_routes() if route.startswith(prefix)})


class AccessMatrixTests(TestCase):
    """Walks the whole address list, so a new page can never be forgotten."""

    @classmethod
    def setUpTestData(cls):
        User.objects.create_user(username="cust", password=PASSWORD, role="customer")
        User.objects.create_user(username="sell", password=PASSWORD, role="seller")

    def seller_addresses(self):
        extra = {"/accounts/settings/", "/accounts/settings/password/"}
        return sorted(set(addresses_starting_with("seller/")) | extra)

    def customer_addresses(self):
        return addresses_starting_with("my/")

    def requests_for(self, addresses):
        for url in addresses:
            for method in ("get", "post"):
                yield url, method

    def test_the_walker_really_finds_the_addresses(self):
        seller = self.seller_addresses()
        self.assertGreater(len(seller), 25)
        for expected in ["/seller/dashboard/", "/seller/overview/", "/seller/businesses/1/select/"]:
            self.assertIn(expected, seller)
        self.assertGreater(len(self.customer_addresses()), 5)

    def test_visitors_are_sent_to_login_from_every_seller_address(self):
        for url, method in self.requests_for(self.seller_addresses()):
            with self.subTest(url=url, method=method):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("accounts:login"), response.url)

    def test_customers_are_refused_at_every_seller_address(self):
        self.client.login(username="cust", password=PASSWORD)
        for url, method in self.requests_for(self.seller_addresses()):
            with self.subTest(url=url, method=method):
                self.assertEqual(getattr(self.client, method)(url).status_code, 403)

    def test_visitors_are_sent_to_login_from_every_customer_address(self):
        for url, method in self.requests_for(self.customer_addresses()):
            with self.subTest(url=url, method=method):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("accounts:login"), response.url)

    def test_sellers_are_refused_at_every_customer_address(self):
        self.client.login(username="sell", password=PASSWORD)
        for url, method in self.requests_for(self.customer_addresses()):
            with self.subTest(url=url, method=method):
                self.assertEqual(getattr(self.client, method)(url).status_code, 403)


class CsrfTests(BusinessTestBase):
    def test_state_changing_seller_requests_need_a_csrf_token(self):
        strict = Client(enforce_csrf_checks=True)
        strict.login(username="seller1", password=PASSWORD)
        for name, args in [
            ("shops:business_select", [self.shop3.pk]),
            ("shops:business_deactivate", [self.shop3.pk]),
            ("shops:business_activate", [self.shop3.pk]),
            ("shops:business_delete", [self.shop3.pk]),
            ("shops:toggle_publish", []),
        ]:
            with self.subTest(view=name):
                self.assertEqual(strict.post(reverse(name, args=args)).status_code, 403)

        self.shop3.refresh_from_db()
        self.assertTrue(self.shop3.is_active)
        self.assertTrue(self.shop3.is_published)
        self.assertTrue(Shop.objects.filter(pk=self.shop3.pk).exists())