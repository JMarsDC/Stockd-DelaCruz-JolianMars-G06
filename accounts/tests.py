from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
PASSWORD = "Testpass123!"


class AccountFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user(
            username="cust", email="cust@example.com", password=PASSWORD, role="customer"
        )
        cls.admin = User.objects.create_user(
            username="adm", email="adm@example.com", password=PASSWORD, role="admin"
        )

    def register_data(self, **overrides):
        data = {
            "username": "newuser",
            "first_name": "New",
            "last_name": "User",
            "email": "new@example.com",
            "password1": "Strongpass123!",
            "password2": "Strongpass123!",
        }
        data.update(overrides)
        return data

    def test_register_creates_customer_even_if_role_is_posted(self):
        resp = self.client.post(reverse("register"), self.register_data(role="admin"))
        self.assertRedirects(resp, reverse("login"))
        self.assertEqual(User.objects.get(username="newuser").role, "customer")

    def test_register_password_mismatch_rejected(self):
        resp = self.client.post(
            reverse("register"), self.register_data(password2="Different123!")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="newuser").exists())

    def test_register_duplicate_email_rejected(self):
        resp = self.client.post(
            reverse("register"), self.register_data(email="CUST@example.com")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="newuser").exists())

    def test_login_with_wrong_password_shows_error(self):
        resp = self.client.post(reverse("login"), {"username": "cust", "password": "wrong"})
        self.assertContains(resp, "Invalid username or password")

    def test_login_sends_each_role_to_its_dashboard(self):
        resp = self.client.post(
            reverse("login"), {"username": "adm", "password": PASSWORD}, follow=True
        )
        self.assertEqual(resp.redirect_chain[-1][0], reverse("admin_dashboard"))
        self.client.logout()
        resp = self.client.post(
            reverse("login"), {"username": "cust", "password": PASSWORD}, follow=True
        )
        self.assertEqual(resp.redirect_chain[-1][0], reverse("customer_dashboard"))

    def test_logout_requires_post(self):
        self.client.login(username="cust", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        resp = self.client.post(reverse("logout"))
        self.assertRedirects(resp, reverse("login"))

    def test_customer_cannot_open_admin_dashboard(self):
        self.client.login(username="cust", password=PASSWORD)
        resp = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(resp.status_code, 403)

    def test_profile_requires_login(self):
        url = reverse("profile")
        resp = self.client.get(url)
        self.assertRedirects(resp, f"{reverse('login')}?next={url}")

    def test_profile_update_changes_only_own_details_and_never_the_role(self):
        self.client.login(username="cust", password=PASSWORD)
        resp = self.client.post(
            reverse("profile_edit"),
            {
                "first_name": "Cu",
                "last_name": "St",
                "email": "cust@example.com",
                "contact_number": "09171234567",
                "role": "admin",
            },
        )
        self.assertRedirects(resp, reverse("profile"))
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.first_name, "Cu")
        self.assertEqual(self.customer.role, "customer")
