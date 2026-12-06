from django.test import TestCase
from django.urls import reverse

from .models import User

PASSWORD = "StrongPass#2026"
NEW_PASSWORD = "BrandNew#2027xy"


class LoginRedirectTests(TestCase):
    def setUp(self):
        User.objects.create_user(username="sell", password=PASSWORD, role="seller")
        User.objects.create_user(username="cust", password=PASSWORD, role="customer")
        self.url = reverse("accounts:login")

    def post_login(self, username, next_url=None):
        data = {"username": username, "password": PASSWORD}
        if next_url:
            data["next"] = next_url
        return self.client.post(self.url, data)

    def test_a_seller_goes_to_the_dashboard(self):
        response = self.post_login("sell")
        self.assertRedirects(response, reverse("shops:seller_dashboard"))

    def test_a_customer_still_goes_to_the_homepage(self):
        response = self.post_login("cust")
        self.assertRedirects(response, reverse("marketplace:home"))

    def test_a_safe_next_address_wins_for_a_seller(self):
        response = self.post_login("sell", "/seller/reports/")
        self.assertRedirects(response, "/seller/reports/", fetch_redirect_response=False)

    def test_a_customer_returns_to_checkout_through_next(self):
        response = self.post_login("cust", "/checkout/")
        self.assertRedirects(response, "/checkout/", fetch_redirect_response=False)

    def test_an_external_next_address_is_ignored(self):
        response = self.post_login("sell", "https://evil.example/")
        self.assertRedirects(response, reverse("shops:seller_dashboard"))

    def test_a_wrong_password_logs_nobody_in(self):
        response = self.client.post(self.url, {"username": "sell", "password": "wrong"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)


class RegistrationRedirectTests(TestCase):
    def register(self, role):
        return self.client.post(
            reverse("accounts:register"),
            {
                "username": "newuser",
                "email": "newuser@example.com",
                "phone": "01700000000",
                "role": role,
                "password1": PASSWORD,
                "password2": PASSWORD,
            },
        )

    def test_a_new_seller_lands_on_the_dashboard(self):
        self.assertRedirects(self.register("seller"), reverse("shops:seller_dashboard"))

    def test_a_new_customer_lands_on_the_homepage(self):
        self.assertRedirects(self.register("customer"), reverse("marketplace:home"))


class AccountSettingsTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(username="sell", password=PASSWORD, role="seller")
        User.objects.create_user(username="cust", password=PASSWORD, role="customer")
        self.settings_url = reverse("accounts:account_settings")
        self.password_url = reverse("accounts:password_change")

    def login(self, username="sell"):
        self.client.login(username=username, password=PASSWORD)

    def save(self, **changes):
        data = {
            "first_name": "Rahim",
            "last_name": "Uddin",
            "email": "rahim@example.com",
            "phone": "01712345678",
        }
        data.update(changes)
        return self.client.post(self.settings_url, data)

    def test_visitors_are_sent_to_login_and_customers_are_refused(self):
        for url in (self.settings_url, self.password_url):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("accounts:login"), response.url)
        self.login("cust")
        for url in (self.settings_url, self.password_url):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_the_page_uses_the_seller_layout(self):
        self.login()
        response = self.client.get(self.settings_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "seller/base_seller.html")

    def test_a_seller_can_change_their_details(self):
        self.login()
        response = self.save()
        self.assertRedirects(response, self.settings_url)
        self.seller.refresh_from_db()
        self.assertEqual(
            (self.seller.first_name, self.seller.last_name, self.seller.email, self.seller.phone),
            ("Rahim", "Uddin", "rahim@example.com", "01712345678"),
        )

    def test_the_username_and_the_role_cannot_be_changed_through_the_form(self):
        self.login()
        self.save(username="hacker", role="admin")
        self.seller.refresh_from_db()
        self.assertEqual((self.seller.username, self.seller.role), ("sell", "seller"))

    def test_an_invalid_email_is_rejected(self):
        self.login()
        response = self.save(email="not-an-email")
        self.assertEqual(response.status_code, 200)
        self.seller.refresh_from_db()
        self.assertEqual(self.seller.email, "")

    def test_a_seller_can_change_the_password_and_stays_logged_in(self):
        self.login()
        response = self.client.post(
            self.password_url,
            {"old_password": PASSWORD, "new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD},
        )
        self.assertRedirects(response, self.settings_url)
        self.seller.refresh_from_db()
        self.assertTrue(self.seller.check_password(NEW_PASSWORD))
        self.assertEqual(self.client.get(self.settings_url).status_code, 200)

    def test_a_wrong_old_password_changes_nothing(self):
        self.login()
        response = self.client.post(
            self.password_url,
            {"old_password": "wrong", "new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD},
        )
        self.assertEqual(response.status_code, 200)
        self.seller.refresh_from_db()
        self.assertTrue(self.seller.check_password(PASSWORD))