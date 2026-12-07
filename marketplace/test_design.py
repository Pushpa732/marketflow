from django.contrib.staticfiles import finders
from django.urls import reverse

from catalog.models import Product
from orders.tests import CheckoutTestBase
from shops.models import Shop


class DesignFilesTests(CheckoutTestBase):
    def test_the_customer_static_files_are_found(self):
        for path in ["css/shop.css", "js/shop.js", "css/marketflow.css", "js/marketflow.js"]:
            with self.subTest(file=path):
                self.assertIsNotNone(finders.find(path))


class LayoutTests(CheckoutTestBase):
    def open_home(self):
        return self.client.get(reverse("marketplace:home"))

    def test_the_customer_layout_uses_its_own_assets_only(self):
        response = self.open_home()
        self.assertContains(response, 'class="mf-shop"')
        for text in ["css/shop.css", "js/shop.js", "js/marketflow.js"]:
            self.assertContains(response, text)
        self.assertNotContains(response, "css/seller.css")
        self.assertNotContains(response, "chart.umd.js")

    def test_a_visitor_sees_the_public_links(self):
        response = self.open_home()
        for name in [
            "marketplace:product_list",
            "marketplace:shop_list",
            "ai_assistant:discover",
            "cart:detail",
            "accounts:login",
            "accounts:register",
        ]:
            with self.subTest(link=name):
                self.assertContains(response, reverse(name))
        self.assertNotContains(response, "Hello, ")
        self.assertIn("cart_count", response.context)

    def test_a_customer_sees_the_customer_links_only(self):
        self.login("cust")
        response = self.open_home()
        self.assertContains(response, "Hello, cust")
        for name in ["orders:order_list", "reviews:my_reviews", "customers:address_list", "accounts:logout"]:
            with self.subTest(link=name):
                self.assertContains(response, reverse(name))
        self.assertNotContains(response, reverse("shops:seller_dashboard"))
        self.assertNotContains(response, reverse("reports:sales_report"))

    def test_a_seller_sees_the_seller_links_only(self):
        self.login("seller1")
        response = self.open_home()
        self.assertContains(response, "Hello, seller1")
        for name in ["shops:seller_dashboard", "orders:seller_order_list", "reports:sales_report"]:
            with self.subTest(link=name):
                self.assertContains(response, reverse(name))
        self.assertNotContains(response, reverse("customers:address_list"))
        self.assertNotContains(response, reverse("orders:order_list"))

    def test_the_active_page_is_highlighted(self):
        response = self.client.get(reverse("marketplace:product_list"))
        self.assertContains(response, 'nav-link active')

    def test_the_search_box_keeps_the_query(self):
        response = self.client.get(reverse("marketplace:search"), {"q": "shirt"})
        self.assertContains(response, 'value="shirt"')

    def test_messages_are_still_shown(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "fresh",
                "email": "fresh@example.com",
                "phone": "01700000000",
                "role": "customer",
                "password1": "StrongPass#2026",
                "password2": "StrongPass#2026",
            },
            follow=True,
        )
        self.assertContains(response, "Your account has been created")


class HomePageTests(CheckoutTestBase):
    def open_home(self):
        return self.client.get(reverse("marketplace:home"))

    def test_latest_products_and_shops_are_shown(self):
        response = self.open_home()
        for text in ["Blue T-Shirt", "Rahim Fashion", "Latest products", "View all products", "View all shops"]:
            with self.subTest(text=text):
                self.assertContains(response, text)

    def test_the_hero_has_a_search_form(self):
        response = self.open_home()
        self.assertContains(response, 'action="%s"' % reverse("marketplace:search"))
        self.assertContains(response, "Welcome to MarketFlow")

    def test_empty_states_are_friendly(self):
        Product.objects.all().delete()
        Shop.objects.all().delete()
        response = self.open_home()
        self.assertContains(response, "No products have been published yet.")
        self.assertContains(response, "No shops have been published yet.")

    def test_a_product_without_stock_and_without_a_picture_is_marked(self):
        Product.objects.filter(pk=self.shirt.pk).update(stock=0)
        response = self.open_home()
        self.assertContains(response, "Out of stock")
        self.assertContains(response, "No image")

    def test_unpublished_products_stay_hidden(self):
        Product.objects.filter(pk=self.shirt.pk).update(is_published=False)
        self.assertNotContains(self.open_home(), "Blue T-Shirt")

    def test_names_are_escaped_everywhere_on_the_page(self):
        Shop.objects.filter(pk=self.shop1.pk).update(name="<script>alert(1)</script>")
        response = self.open_home()
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")