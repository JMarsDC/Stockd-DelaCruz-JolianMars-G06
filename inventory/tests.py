from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone
from django.views.defaults import server_error

from .models import Item, Storage

User = get_user_model()
PASSWORD = "Testpass123!"


class InventoryTestBase(TestCase):
    """Two customers (alice, bob), one admin, and one storage with one item for alice."""

    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user(
            username="alice", email="alice@example.com", password=PASSWORD, role="customer"
        )
        cls.bob = User.objects.create_user(
            username="bob", email="bob@example.com", password=PASSWORD, role="customer"
        )
        cls.admin = User.objects.create_user(
            username="boss", email="boss@example.com", password=PASSWORD, role="admin"
        )
        cls.pantry = Storage.objects.create(owner=cls.alice, name="Pantry", storage_type="pantry")
        cls.rice = Item.objects.create(
            storage=cls.pantry, owner=cls.alice, name="Rice", quantity=Decimal("2.00"), unit="kg"
        )

    def login_as(self, user):
        self.assertTrue(self.client.login(username=user.username, password=PASSWORD))

    def item_data(self, **overrides):
        data = {"name": "Beans", "quantity": "3", "unit": "pcs", "expiry_date": "", "notes": ""}
        data.update(overrides)
        return data


class StorageTests(InventoryTestBase):
    def test_create_storage_valid(self):
        self.login_as(self.alice)
        resp = self.client.post(
            reverse("storage_create"),
            {"name": "Fridge", "storage_type": "fridge", "description": ""},
        )
        storage = Storage.objects.get(name="Fridge")
        self.assertRedirects(resp, reverse("storage_detail", args=[storage.pk]))
        self.assertEqual(storage.owner, self.alice)

    def test_create_storage_name_too_short(self):
        self.login_as(self.alice)
        resp = self.client.post(
            reverse("storage_create"), {"name": "A", "storage_type": "pantry", "description": ""}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFormError(
            resp.context["form"], "name", "Storage name must be at least 2 characters."
        )
        self.assertEqual(Storage.objects.count(), 1)

    def test_create_storage_duplicate_name_ignores_case(self):
        self.login_as(self.alice)
        resp = self.client.post(
            reverse("storage_create"), {"name": "pantry", "storage_type": "pantry", "description": ""}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFormError(
            resp.context["form"], "name", "You already have a storage with this name."
        )
        self.assertEqual(Storage.objects.count(), 1)

    def test_two_users_can_use_the_same_storage_name(self):
        self.login_as(self.bob)
        self.client.post(
            reverse("storage_create"), {"name": "Pantry", "storage_type": "pantry", "description": ""}
        )
        self.assertEqual(Storage.objects.filter(name="Pantry").count(), 2)

    def test_storage_list_shows_only_own_storages(self):
        self.login_as(self.bob)
        resp = self.client.get(reverse("storage_list"))
        self.assertContains(resp, "No storage yet")
        self.assertNotContains(resp, "Pantry")
        self.login_as(self.alice)
        resp = self.client.get(reverse("storage_list"))
        self.assertContains(resp, "Pantry")

    def test_edit_storage_valid(self):
        self.login_as(self.alice)
        resp = self.client.post(
            reverse("storage_edit", args=[self.pantry.pk]),
            {"name": "Dry Pantry", "storage_type": "pantry", "description": ""},
        )
        self.assertRedirects(resp, reverse("storage_detail", args=[self.pantry.pk]))
        self.pantry.refresh_from_db()
        self.assertEqual(self.pantry.name, "Dry Pantry")

    def test_delete_page_does_not_delete_on_get(self):
        self.login_as(self.alice)
        resp = self.client.get(reverse("storage_delete", args=[self.pantry.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(Storage.objects.filter(pk=self.pantry.pk).exists())

    def test_delete_storage_post_removes_its_items(self):
        self.login_as(self.alice)
        resp = self.client.post(reverse("storage_delete", args=[self.pantry.pk]))
        self.assertRedirects(resp, reverse("storage_list"))
        self.assertFalse(Storage.objects.filter(pk=self.pantry.pk).exists())
        self.assertEqual(Item.objects.count(), 0)


class ItemTests(InventoryTestBase):
    def test_add_item_valid(self):
        self.login_as(self.alice)
        resp = self.client.post(reverse("item_add", args=[self.pantry.pk]), self.item_data())
        self.assertRedirects(resp, reverse("storage_detail", args=[self.pantry.pk]))
        item = Item.objects.get(name="Beans")
        self.assertEqual(item.owner, self.alice)
        self.assertEqual(item.storage, self.pantry)

    def test_add_item_zero_quantity_rejected(self):
        self.login_as(self.alice)
        resp = self.client.post(
            reverse("item_add", args=[self.pantry.pk]), self.item_data(quantity="0")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("quantity", resp.context["form"].errors)
        self.assertFalse(Item.objects.filter(name="Beans").exists())

    def test_add_item_negative_quantity_rejected(self):
        self.login_as(self.alice)
        resp = self.client.post(
            reverse("item_add", args=[self.pantry.pk]), self.item_data(quantity="-5")
        )
        self.assertIn("quantity", resp.context["form"].errors)
        self.assertFalse(Item.objects.filter(name="Beans").exists())

    def test_add_item_past_expiry_rejected(self):
        self.login_as(self.alice)
        yesterday = timezone.localdate() - timedelta(days=1)
        resp = self.client.post(
            reverse("item_add", args=[self.pantry.pk]),
            self.item_data(expiry_date=yesterday.isoformat()),
        )
        self.assertIn("expiry_date", resp.context["form"].errors)
        self.assertFalse(Item.objects.filter(name="Beans").exists())

    def test_add_item_duplicate_name_in_same_storage_rejected(self):
        self.login_as(self.alice)
        resp = self.client.post(
            reverse("item_add", args=[self.pantry.pk]), self.item_data(name="rice")
        )
        self.assertIn("name", resp.context["form"].errors)
        self.assertEqual(Item.objects.filter(storage=self.pantry).count(), 1)

    def test_edit_item_quantity(self):
        self.login_as(self.alice)
        resp = self.client.post(
            reverse("item_edit", args=[self.rice.pk]),
            self.item_data(name="Rice", quantity="5", unit="kg"),
        )
        self.assertRedirects(resp, reverse("storage_detail", args=[self.pantry.pk]))
        self.rice.refresh_from_db()
        self.assertEqual(self.rice.quantity, Decimal("5.00"))

    def test_delete_item_post(self):
        self.login_as(self.alice)
        resp = self.client.post(reverse("item_delete", args=[self.rice.pk]))
        self.assertRedirects(resp, reverse("storage_detail", args=[self.pantry.pk]))
        self.assertFalse(Item.objects.filter(pk=self.rice.pk).exists())

    def test_item_owner_always_matches_storage_owner(self):
        item = Item(storage=self.pantry, owner=self.bob, name="Salt", quantity=Decimal("1"))
        item.save()
        self.assertEqual(item.owner, self.alice)


class AccessControlTests(InventoryTestBase):
    def test_storage_list_requires_login(self):
        url = reverse("storage_list")
        resp = self.client.get(url)
        self.assertRedirects(resp, f"{reverse('login')}?next={url}")

    def test_add_item_requires_login(self):
        url = reverse("item_add", args=[self.pantry.pk])
        resp = self.client.get(url)
        self.assertRedirects(resp, f"{reverse('login')}?next={url}")

    def test_cannot_view_other_users_storage(self):
        self.login_as(self.bob)
        resp = self.client.get(reverse("storage_detail", args=[self.pantry.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_cannot_edit_other_users_storage(self):
        self.login_as(self.bob)
        resp = self.client.post(
            reverse("storage_edit", args=[self.pantry.pk]),
            {"name": "Hacked", "storage_type": "pantry", "description": ""},
        )
        self.assertEqual(resp.status_code, 404)
        self.pantry.refresh_from_db()
        self.assertEqual(self.pantry.name, "Pantry")

    def test_cannot_delete_other_users_storage(self):
        self.login_as(self.bob)
        resp = self.client.post(reverse("storage_delete", args=[self.pantry.pk]))
        self.assertEqual(resp.status_code, 404)
        self.assertTrue(Storage.objects.filter(pk=self.pantry.pk).exists())

    def test_cannot_add_item_to_other_users_storage(self):
        self.login_as(self.bob)
        resp = self.client.post(reverse("item_add", args=[self.pantry.pk]), self.item_data())
        self.assertEqual(resp.status_code, 404)
        self.assertFalse(Item.objects.filter(name="Beans").exists())

    def test_cannot_edit_other_users_item(self):
        self.login_as(self.bob)
        resp = self.client.post(
            reverse("item_edit", args=[self.rice.pk]),
            self.item_data(name="Rice", quantity="99", unit="kg"),
        )
        self.assertEqual(resp.status_code, 404)
        self.rice.refresh_from_db()
        self.assertEqual(self.rice.quantity, Decimal("2.00"))

    def test_cannot_delete_other_users_item(self):
        self.login_as(self.bob)
        resp = self.client.post(reverse("item_delete", args=[self.rice.pk]))
        self.assertEqual(resp.status_code, 404)
        self.assertTrue(Item.objects.filter(pk=self.rice.pk).exists())

    def test_customer_blocked_from_all_storages_page(self):
        self.login_as(self.alice)
        resp = self.client.get(reverse("all_storages"))
        self.assertEqual(resp.status_code, 403)

    def test_admin_can_view_all_storages(self):
        self.login_as(self.admin)
        resp = self.client.get(reverse("all_storages"))
        self.assertContains(resp, "Pantry")

    def test_admin_can_view_but_not_edit_a_customers_storage(self):
        self.login_as(self.admin)
        resp = self.client.get(reverse("storage_detail", args=[self.pantry.pk]))
        self.assertEqual(resp.status_code, 200)
        resp = self.client.post(
            reverse("storage_edit", args=[self.pantry.pk]),
            {"name": "Changed", "storage_type": "pantry", "description": ""},
        )
        self.assertEqual(resp.status_code, 404)


class ErrorPageTests(InventoryTestBase):
    def test_unknown_storage_id_shows_custom_404(self):
        self.login_as(self.alice)
        resp = self.client.get(reverse("storage_detail", args=[999999]))
        self.assertContains(resp, "Page not found", status_code=404)

    def test_forbidden_page_shows_custom_403(self):
        self.login_as(self.alice)
        resp = self.client.get(reverse("all_storages"))
        self.assertContains(resp, "Access denied", status_code=403)

    def test_server_error_page_renders(self):
        resp = server_error(RequestFactory().get("/"))
        self.assertEqual(resp.status_code, 500)
        self.assertIn(b"Something went wrong", resp.content)
