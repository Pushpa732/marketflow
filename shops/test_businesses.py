from decimal import Decimal

from django.urls import reverse

from catalog.models import Category, Product
from orders.models import Order

from .helpers import MAX_SHOPS_PER_SELLER, SESSION_KEY
from .models import Shop
from .test_dashboard import DashboardTestBase


class BusinessTestBase(DashboardTestBase):
    """seller1 owns two businesses: shop1 (Rahim Fashion) and shop3 (Rahim Electronics)."""

    def setUp(self):
        super().setUp()
        self.seller1 = self.shop1.owner
        self.seller2 = self.shop2.owner
        self.shop3 = Shop.objects.create(
            owner=self.seller1, name="Rahim Electronics", description="Gadgets", is_published=True
        )
        self.gadget = Product.objects.create(
            shop=self.shop3, name="Phone Charger", price=Decimal("500.00"), stock=20, is_published=True
        )

    def select(self, shop, **extra):
        return self.client.post(reverse("shops:business_select", args=[shop.pk]), extra)

    def force_session(self, value):
        session = self.client.session
        session[SESSION_KEY] = value
        session.save()

    def dashboard_shop(self):
        return self.client.get(reverse("shops:seller_dashboard")).context["shop"]

    def business_data(self, **changes):
        data = {
            "name": "New Business",
            "description": "A new business",
            "category": "General",
            "delivery_charge": "60",
        }
        data.update(changes)
        return data


class OwnershipModelTests(BusinessTestBase):
    def test_a_seller_can_own_several_businesses(self):
        self.assertEqual(self.seller1.shops.count(), 2)
        self.assertEqual(self.seller2.shops.count(), 1)

    def test_new_businesses_are_active(self):
        self.assertTrue(self.shop3.is_active)

    def test_slugs_stay_unique_for_the_same_name(self):
        twin = Shop.objects.create(owner=self.seller2, name="Rahim Electronics")
        self.assertEqual(twin.slug, "rahim-electronics-2")


class CurrentBusinessTests(BusinessTestBase):
    def test_the_first_active_business_is_used_by_default(self):
        self.login("seller1")
        self.assertEqual(self.dashboard_shop(), self.shop1)

    def test_selecting_a_business_changes_the_dashboard(self):
        self.login("seller1")
        self.assertRedirects(self.select(self.shop3), reverse("shops:seller_dashboard"))
        self.assertEqual(self.dashboard_shop(), self.shop3)
        self.select(self.shop1)
        self.assertEqual(self.dashboard_shop(), self.shop1)

    def test_the_session_is_never_trusted(self):
        self.login("seller1")
        self.force_session(self.shop2.pk)  # a business of another seller
        self.assertEqual(self.dashboard_shop(), self.shop1)
        self.force_session("abc")
        self.assertEqual(self.dashboard_shop(), self.shop1)
        self.force_session(999999)
        self.assertEqual(self.dashboard_shop(), self.shop1)

    def test_a_seller_cannot_select_another_sellers_business(self):
        self.login("seller1")
        self.select(self.shop3)
        self.assertEqual(self.select(self.shop2).status_code, 404)
        self.assertEqual(self.dashboard_shop(), self.shop3)

    def test_selecting_needs_a_post_request(self):
        self.login("seller1")
        response = self.client.get(reverse("shops:business_select", args=[self.shop3.pk]))
        self.assertEqual(response.status_code, 405)

    def test_a_safe_next_address_is_followed_and_an_external_one_is_ignored(self):
        self.login("seller1")
        response = self.select(self.shop3, next="/seller/products/")
        self.assertRedirects(response, "/seller/products/", fetch_redirect_response=False)
        response = self.select(self.shop1, next="https://evil.example/")
        self.assertRedirects(response, reverse("shops:seller_dashboard"))


class BusinessListTests(BusinessTestBase):
    def test_only_own_businesses_are_listed_with_their_numbers(self):
        self.make_order(self.shop1, Order.Status.COMPLETED, "510.00")
        self.make_order(self.shop1, Order.Status.PENDING, "300.00")
        self.make_order(self.shop3, Order.Status.CONFIRMED, "200.00")
        self.make_order(self.shop2, Order.Status.COMPLETED, "999.00")

        self.login("seller1")
        response = self.client.get(reverse("shops:business_list"))
        self.assertEqual(response.status_code, 200)
        rows = {shop.pk: shop for shop in response.context["rows"]}
        self.assertEqual(set(rows), {self.shop1.pk, self.shop3.pk})
        self.assertNotContains(response, "Karim Books")

        self.assertEqual(rows[self.shop1.pk].revenue, Decimal("510.00"))
        self.assertEqual(rows[self.shop1.pk].order_total, 2)
        self.assertEqual(rows[self.shop1.pk].pending_total, 1)
        self.assertEqual(rows[self.shop1.pk].product_total, 1)
        self.assertEqual(rows[self.shop3.pk].revenue, Decimal("200.00"))
        self.assertEqual(rows[self.shop3.pk].order_total, 1)

    def test_the_selected_business_is_marked(self):
        self.login("seller1")
        self.select(self.shop3)
        response = self.client.get(reverse("shops:business_list"))
        self.assertEqual(response.context["current_id"], self.shop3.pk)
        self.assertContains(response, "Working on")


class CreateAndEditTests(BusinessTestBase):
    def test_a_seller_can_create_another_business(self):
        self.login("seller1")
        response = self.client.post(reverse("shops:business_create"), self.business_data())
        self.assertRedirects(response, reverse("shops:seller_dashboard"))
        shop = Shop.objects.get(name="New Business")
        self.assertEqual(shop.owner, self.seller1)
        self.assertTrue(shop.is_active)
        self.assertFalse(shop.is_published)
        self.assertEqual(self.dashboard_shop(), shop)
        self.assertEqual(self.seller1.shops.count(), 3)

    def test_the_owner_cannot_be_chosen_in_the_form(self):
        self.login("seller1")
        self.client.post(reverse("shops:business_create"), self.business_data(owner=self.seller2.pk))
        self.assertEqual(Shop.objects.get(name="New Business").owner, self.seller1)

    def test_a_duplicate_name_is_refused_for_the_same_seller_only(self):
        self.login("seller1")
        response = self.client.post(
            reverse("shops:business_create"), self.business_data(name="rahim FASHION")
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already have a business with this name")
        self.assertEqual(self.seller1.shops.count(), 2)

        self.client.logout()
        self.login("seller2")
        self.client.post(reverse("shops:business_create"), self.business_data(name="Rahim Fashion"))
        self.assertEqual(self.seller2.shops.count(), 2)

    def test_the_limit_of_businesses_is_enforced(self):
        for number in range(MAX_SHOPS_PER_SELLER - 2):
            Shop.objects.create(owner=self.seller1, name=f"Extra {number}")
        self.assertEqual(self.seller1.shops.count(), MAX_SHOPS_PER_SELLER)

        self.login("seller1")
        self.assertRedirects(
            self.client.get(reverse("shops:business_create")), reverse("shops:business_list")
        )
        self.client.post(reverse("shops:business_create"), self.business_data())
        self.assertEqual(self.seller1.shops.count(), MAX_SHOPS_PER_SELLER)

    def test_a_seller_can_edit_one_of_their_businesses(self):
        before = self.shop1.delivery_charge
        self.login("seller1")
        response = self.client.post(
            reverse("shops:business_edit", args=[self.shop3.pk]),
            self.business_data(name="Rahim Gadgets", delivery_charge="120"),
        )
        self.assertRedirects(response, reverse("shops:business_list"))
        self.shop3.refresh_from_db()
        self.shop1.refresh_from_db()
        self.assertEqual((self.shop3.name, self.shop3.delivery_charge), ("Rahim Gadgets", Decimal("120")))
        self.assertEqual((self.shop1.name, self.shop1.delivery_charge), ("Rahim Fashion", before))

    def test_the_old_profile_page_edits_the_selected_business(self):
        self.login("seller1")
        self.select(self.shop3)
        self.client.post(reverse("shops:shop_profile"), self.business_data(name="Renamed Electronics"))
        self.shop1.refresh_from_db()
        self.shop3.refresh_from_db()
        self.assertEqual(self.shop3.name, "Renamed Electronics")
        self.assertEqual(self.shop1.name, "Rahim Fashion")


class EachBusinessHasItsOwnDataTests(BusinessTestBase):
    def test_the_product_list_follows_the_selected_business(self):
        self.login("seller1")
        self.select(self.shop1)
        page = self.client.get(reverse("catalog:product_list"))
        self.assertContains(page, "Blue T-Shirt")
        self.assertNotContains(page, "Phone Charger")

        self.select(self.shop3)
        page = self.client.get(reverse("catalog:product_list"))
        self.assertContains(page, "Phone Charger")
        self.assertNotContains(page, "Blue T-Shirt")
    def test_new_products_go_to_the_selected_business(self):
        category = Category.objects.create(name="Gadgets")
        self.login("seller1")
        self.select(self.shop3)
        self.client.post(
            reverse("catalog:product_create"),
            {
                "name": "USB Cable",
                "category": category.pk,
                "description": "1 metre",
                "price": "150.00",
                "stock": "10",
                "low_stock_threshold": "2",
            },
        )
        self.assertEqual(Product.objects.get(name="USB Cable").shop, self.shop3)
    def test_the_order_list_follows_the_selected_business(self):
        first = self.make_order(self.shop1, Order.Status.PENDING, "510.00")
        third = self.make_order(self.shop3, Order.Status.PENDING, "300.00")
        self.login("seller1")

        self.select(self.shop1)
        page = self.client.get(reverse("orders:seller_order_list"))
        self.assertContains(page, first.order_number)
        self.assertNotContains(page, third.order_number)

        self.select(self.shop3)
        page = self.client.get(reverse("orders:seller_order_list"))
        self.assertContains(page, third.order_number)
        self.assertNotContains(page, first.order_number)

    def test_an_order_of_the_other_business_needs_that_business_to_be_selected(self):
        third = self.make_order(self.shop3, Order.Status.PENDING, "300.00")
        self.login("seller1")
        self.select(self.shop1)
        url = reverse("orders:seller_order_detail", args=[third.order_number])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.select(self.shop3)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_another_sellers_order_is_never_found(self):
        foreign = self.make_order(self.shop1, Order.Status.PENDING, "510.00")
        self.login("seller2")
        url = reverse("orders:seller_order_detail", args=[foreign.order_number])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_the_dashboard_revenue_is_per_business(self):
        self.make_order(self.shop1, Order.Status.COMPLETED, "510.00")
        self.make_order(self.shop3, Order.Status.COMPLETED, "200.00")
        self.login("seller1")
        self.select(self.shop1)
        self.assertEqual(self.client.get(reverse("shops:seller_dashboard")).context["stats"]["revenue"], Decimal("510.00"))
        self.select(self.shop3)
        self.assertEqual(self.client.get(reverse("shops:seller_dashboard")).context["stats"]["revenue"], Decimal("200.00"))


class DeactivateTests(BusinessTestBase):
    def test_deactivating_hides_the_business_but_keeps_its_data(self):
        self.login("seller1")
        order = self.make_order(self.shop3, Order.Status.PENDING, "300.00")
        response = self.client.post(reverse("shops:business_deactivate", args=[self.shop3.pk]))
        self.assertRedirects(response, reverse("shops:business_list"))
        self.shop3.refresh_from_db()
        self.assertFalse(self.shop3.is_active)
        self.assertFalse(self.shop3.is_published)
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())
        self.assertTrue(Product.objects.filter(pk=self.gadget.pk).exists())

        public = self.client.get(reverse("marketplace:shop_detail", args=[self.shop3.slug]))
        self.assertEqual(public.status_code, 404)
        self.assertNotContains(self.client.get(reverse("marketplace:home")), "Rahim Electronics")

    def test_an_inactive_business_cannot_be_published(self):
        self.login("seller1")
        self.select(self.shop3)
        self.client.post(reverse("shops:business_deactivate", args=[self.shop3.pk]))
        response = self.client.post(reverse("shops:toggle_publish"), follow=True)
        self.assertContains(response, "Reactivate this business")
        self.shop3.refresh_from_db()
        self.assertFalse(self.shop3.is_published)
        self.assertContains(self.client.get(reverse("shops:seller_dashboard")), "Inactive")

    def test_reactivating_keeps_the_business_a_draft(self):
        self.login("seller1")
        self.client.post(reverse("shops:business_deactivate", args=[self.shop3.pk]))
        self.client.post(reverse("shops:business_activate", args=[self.shop3.pk]))
        self.shop3.refresh_from_db()
        self.assertTrue(self.shop3.is_active)
        self.assertFalse(self.shop3.is_published)

    def test_orders_of_an_inactive_business_can_still_be_managed(self):
        order = self.make_order(self.shop3, Order.Status.PENDING, "300.00")
        self.login("seller1")
        self.client.post(reverse("shops:business_deactivate", args=[self.shop3.pk]))
        self.select(self.shop3)
        page = self.client.get(reverse("orders:seller_order_list"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, order.order_number)

    def test_deactivating_needs_a_post_request(self):
        self.login("seller1")
        response = self.client.get(reverse("shops:business_deactivate", args=[self.shop3.pk]))
        self.assertEqual(response.status_code, 405)


class DeleteTests(BusinessTestBase):
    def test_a_business_without_orders_can_be_deleted_with_its_products(self):
        self.login("seller1")
        page = self.client.get(reverse("shops:business_delete", args=[self.shop3.pk]))
        self.assertContains(page, "cannot be undone")
        response = self.client.post(reverse("shops:business_delete", args=[self.shop3.pk]))
        self.assertRedirects(response, reverse("shops:business_list"))
        self.assertFalse(Shop.objects.filter(pk=self.shop3.pk).exists())
        self.assertFalse(Product.objects.filter(pk=self.gadget.pk).exists())
        self.assertTrue(Shop.objects.filter(pk=self.shop1.pk).exists())

    def test_a_business_with_orders_cannot_be_deleted(self):
        self.make_order(self.shop3, Order.Status.COMPLETED, "300.00")
        self.login("seller1")
        page = self.client.get(reverse("shops:business_delete", args=[self.shop3.pk]))
        self.assertContains(page, "cannot be deleted")
        response = self.client.post(reverse("shops:business_delete", args=[self.shop3.pk]), follow=True)
        self.assertContains(response, "has orders")
        self.assertTrue(Shop.objects.filter(pk=self.shop3.pk).exists())

    def test_deleting_the_selected_business_falls_back_to_another_one(self):
        self.login("seller1")
        self.select(self.shop3)
        self.client.post(reverse("shops:business_delete", args=[self.shop3.pk]))
        self.assertEqual(self.dashboard_shop(), self.shop1)


class IsolationTests(BusinessTestBase):
    ACTIONS = [
        ("business_edit", "get"),
        ("business_edit", "post"),
        ("business_select", "post"),
        ("business_deactivate", "post"),
        ("business_activate", "post"),
        ("business_delete", "get"),
        ("business_delete", "post"),
    ]

    def test_another_seller_gets_a_404_for_every_business_address(self):
        self.login("seller2")
        for target in (self.shop1, self.shop3):
            for name, method in self.ACTIONS:
                with self.subTest(business=target.name, action=name, method=method):
                    url = reverse(f"shops:{name}", args=[target.pk])
                    self.assertEqual(getattr(self.client, method)(url).status_code, 404)
        for target in (self.shop1, self.shop3):
            target.refresh_from_db()
            self.assertTrue(target.is_active)
        self.assertEqual(Shop.objects.count(), 3)

    def test_customers_are_refused_and_visitors_sent_to_login(self):
        urls = [
            ("get", reverse("shops:business_list")),
            ("get", reverse("shops:business_create")),
            ("get", reverse("shops:business_edit", args=[self.shop1.pk])),
            ("post", reverse("shops:business_select", args=[self.shop1.pk])),
            ("post", reverse("shops:business_deactivate", args=[self.shop1.pk])),
            ("post", reverse("shops:business_activate", args=[self.shop1.pk])),
            ("get", reverse("shops:business_delete", args=[self.shop1.pk])),
        ]
        for method, url in urls:
            with self.subTest(visitor=url):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("accounts:login"), response.url)
        self.login("cust")
        for method, url in urls:
            with self.subTest(customer=url):
                self.assertEqual(getattr(self.client, method)(url).status_code, 403)