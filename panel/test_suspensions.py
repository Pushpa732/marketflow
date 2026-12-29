from datetime import timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Product
from orders.models import Order
from orders.tests import PASSWORD, CheckoutTestBase
from shops.models import Shop

from . import moderation, suspension
from .models import AuditLog, Complaint, ShopWarning


class Base(CheckoutTestBase):
    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_user(username="boss", password=PASSWORD, role="admin")

    def order(self, shop=None, customer=None):
        return Order.objects.create(
            customer=customer or self.customer, shop=shop or self.shop1, subtotal=Decimal("450"),
            delivery_charge=Decimal("60"), total=Decimal("510"), shipping_name="x", shipping_phone="01712345678",
            shipping_address="x", shipping_city="x",
        )


class SuspensionTests(Base):
    def suspend(self, **kwargs):
        return suspension.suspend_shop(self.admin, self.shop1, "prohibited", **kwargs)

    def test_suspended_shop_is_hidden_from_customers(self):
        self.suspend()
        for url in [
            reverse("marketplace:shop_detail", args=[self.shop1.slug]),
            reverse("marketplace:product_detail", args=[self.shirt.slug]),
        ]:
            self.assertEqual(self.client.get(url).status_code, 404)
        for url in [
            reverse("marketplace:home"),
            reverse("marketplace:product_list"),
            reverse("marketplace:shop_list"),
            reverse("marketplace:search") + "?q=Rahim",
            reverse("marketplace:search") + "?q=Shirt",
        ]:
            response = self.client.get(url)
            self.assertNotContains(response, reverse("marketplace:shop_detail", args=[self.shop1.slug]))
            self.assertNotContains(response, reverse("marketplace:product_detail", args=[self.shirt.slug]))
        self.assertEqual(self.client.post(reverse("cart:add", args=[self.shirt.pk])).status_code, 404)

    def test_item_already_in_the_cart_cannot_be_ordered(self):
        self.login()
        self.add(self.shirt)
        self.suspend()
        self.client.post(self.url, {"address": self.home.pk, "expected_total": "510.00", "payment_method": "cod", "agree_terms": "yes"})
        self.assertEqual(Order.objects.count(), 0)

    def test_nothing_on_the_shop_is_changed_and_lifting_restores_it(self):
        self.suspend()
        self.shop1.refresh_from_db()
        self.assertTrue(self.shop1.is_published)
        suspension.lift_suspension(self.admin, self.shop1)
        self.assertEqual(self.client.get(reverse("marketplace:shop_detail", args=[self.shop1.slug])).status_code, 200)

    def test_end_date(self):
        row = self.suspend(ends_on=timezone.localdate())
        self.assertTrue(row.is_active)
        row.ends_on = timezone.localdate() - timedelta(days=1)
        row.save()
        self.assertIsNone(suspension.active_suspension(self.shop1))

    def test_rules(self):
        with self.assertRaises(moderation.ModerationError):
            self.suspend(ends_on=timezone.localdate() - timedelta(days=1))
        with self.assertRaises(moderation.ModerationError):
            suspension.suspend_shop(self.admin, self.shop1, "other")
        self.suspend()
        with self.assertRaises(moderation.ModerationError):
            self.suspend()
        self.assertEqual(AuditLog.objects.filter(action="shop.suspend").count(), 1)

    def test_seller_can_still_finish_an_order_and_sees_why(self):
        order = self.order()
        self.suspend(note="Banned goods found")
        self.login("seller1")
        response = self.client.get(reverse("shops:seller_dashboard"))
        self.assertContains(response, "Banned goods found")
        self.client.post(reverse("orders:seller_order_action", args=[order.order_number]), {"action": "reject"})
        order.refresh_from_db()
        self.assertEqual(order.status, "rejected")

    def test_suspended_shop_cannot_be_deleted(self):
        self.suspend()
        self.login("seller1")
        self.client.post(reverse("shops:business_delete", args=[self.shop1.pk]))
        self.assertTrue(Shop.objects.filter(pk=self.shop1.pk).exists())


class WarningTests(Base):
    def test_warning_stays_until_the_owner_acknowledges_it(self):
        row = suspension.warn_shop(self.admin, self.shop1, "Fix your product photos")
        url = reverse("moderation:acknowledge_warning", args=[row.pk])
        self.login("seller2")
        self.assertEqual(self.client.post(url).status_code, 404)
        self.login("seller1")
        self.assertContains(self.client.get(reverse("shops:seller_dashboard")), "Fix your product photos")
        self.client.post(url)
        self.assertNotContains(self.client.get(reverse("shops:seller_dashboard")), "Fix your product photos")
        self.assertIsNotNone(ShopWarning.objects.get().acknowledged_at)


class ComplaintTests(Base):
    def report(self, **data):
        data = {"reason": "fake", "details": "Not the real brand", **data}
        return self.client.post(reverse("report:shop", args=[self.shop1.slug]), data)

    def test_only_customers_who_ordered_from_the_shop(self):
        self.order(customer=self.customer)
        self.assertEqual(self.report().status_code, 302)  # visitor: to the login page
        self.assertEqual(Complaint.objects.count(), 0)
        for name in ["other", "seller1"]:
            self.login(name)
            self.assertEqual(self.report().status_code, 403)
        self.login()
        self.report()
        self.report()
        self.assertEqual(Complaint.objects.count(), 1)

    def test_somebody_elses_order_is_refused(self):
        self.order()
        theirs = self.order(customer=self.other_customer)
        self.login()
        self.assertEqual(self.report(order=theirs.pk).status_code, 200)
        self.assertEqual(Complaint.objects.count(), 0)

    def test_queue(self):
        self.order()
        self.login()
        self.report()
        complaint = Complaint.objects.get()
        self.login("boss")
        url = reverse("panel:complaint_update", args=[complaint.pk])
        self.client.post(url, {"status": "resolved"})  # no note: refused
        complaint.refresh_from_db()
        self.assertEqual(complaint.status, "open")
        self.client.post(url, {"status": "under_review"})
        self.client.post(url, {"status": "resolved", "note": "Seller refunded"})
        complaint.refresh_from_db()
        self.assertEqual(complaint.status, "resolved")
        self.assertContains(self.client.get(reverse("panel:complaint_detail", args=[complaint.pk])), "Seller refunded")


class EvidenceTests(Base):
    def test_seller_cannot_delete_or_edit_a_removed_product(self):
        moderation.restrict_product(self.admin, self.shirt, "removed", "counterfeit")
        self.login("seller1")
        self.client.post(reverse("catalog:product_delete", args=[self.shirt.pk]))
        self.client.post(reverse("catalog:product_edit", args=[self.shirt.pk]), {"name": "Changed"})
        self.client.post(reverse("shops:business_delete", args=[self.shop1.pk]))
        self.assertEqual(Product.objects.get(pk=self.shirt.pk).name, "Blue T-Shirt")


class AccessTests(Base):
    def test_admin_pages_are_closed_to_everyone_else(self):
        pk = self.shop1.pk
        urls = [reverse("panel:shop_list"), reverse("panel:shop_detail", args=[pk]), reverse("panel:complaint_list")]
        posts = [reverse("panel:" + n, args=[pk]) for n in ("shop_suspend", "shop_lift", "shop_warn")]
        for url in urls + posts:
            self.assertEqual(self.client.post(url).status_code, 302)
        for name in ["cust", "seller1"]:
            self.login(name)
            for url in urls + posts:
                self.assertEqual(self.client.post(url).status_code, 403)
        self.login("boss")
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(reverse("panel:dashboard")).status_code, 200)