"""No number typed anywhere may become negative, and stock can never be oversold."""
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from catalog.models import Product
from orders.models import Order
from orders.tests import PASSWORD, CheckoutTestBase

BAD = ["-1", "-0.01", "-999999", "abc", "1e9", "NaN", "Infinity"]


class NegativeNumberTests(CheckoutTestBase):
    def product_data(self, **changes):
        return {
            "name": "Blue T-Shirt", "price": "450", "stock": "10", "low_stock_threshold": "5",
            "description": "", **changes,
        }

    def test_product_price_stock_and_alert_level(self):
        self.login("seller1")
        url = reverse("catalog:product_edit", args=[self.shirt.pk])
        for field in ["price", "stock", "low_stock_threshold"]:
            for value in ["-1", "-0.01", "abc", "NaN", "Infinity"]:
                self.client.post(url, self.product_data(**{field: value}))
        self.client.post(url, self.product_data(price="0"))
        self.shirt.refresh_from_db()
        self.assertEqual((self.shirt.price, self.shirt.stock, self.shirt.low_stock_threshold), (Decimal("450"), 10, 5))

    def test_csv_import(self):
        self.login("seller1")
        for row in ["Bad,-5,1", "Bad,5,-1", "Bad,0,1", "Bad,NaN,1", "Bad,5,1.5"]:
            upload = SimpleUploadedFile("p.csv", f"name,price,stock\n{row}\n".encode())
            self.client.post(reverse("catalog:product_import"), {"file": upload})
        self.assertFalse(Product.objects.filter(name="Bad").exists())

    def test_delivery_charge(self):
        self.login("seller1")
        url = reverse("shops:business_edit", args=[self.shop1.pk])
        for value in BAD:
            self.client.post(url, {"name": "Rahim Fashion", "description": "Clothes", "delivery_charge": value})
        self.shop1.refresh_from_db()
        self.assertEqual(self.shop1.delivery_charge, Decimal("60.00"))

    def test_cart_quantities(self):
        self.login()
        for value in BAD + ["0", "1.5"]:
            self.client.post(reverse("cart:add", args=[self.shirt.pk]), {"quantity": value})
        self.assertEqual(self.client.session.get("cart", {}), {})
        self.add(self.shirt, 2)
        for value in ["-1", "abc"]:
            self.client.post(reverse("cart:update", args=[self.shirt.pk]), {"quantity": value})
        self.assertEqual(self.client.session["cart"], {str(self.shirt.pk): 2})

    def test_out_of_stock_cannot_be_added_or_ordered(self):
        self.login()
        self.add(self.shirt, 500)
        self.assertEqual(self.client.session["cart"], {str(self.shirt.pk): 10})  # limited to the stock
        Product.objects.filter(pk=self.shirt.pk).update(stock=0)
        self.client.post(self.url, {"address": self.home.pk, "expected_total": "4560.00", "payment_method": "cod", "agree_terms": "yes"})
        self.add(self.shirt, 1)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(self.client.session["cart"], {})
        page = self.client.get(reverse("marketplace:product_detail", args=[self.shirt.slug]))
        self.assertContains(page, "Out of stock")