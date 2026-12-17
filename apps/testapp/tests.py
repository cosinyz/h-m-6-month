from django.contrib import admin
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.urls import reverse
from rest_framework.test import APIClient

from apps.testapp.admin import CustomUserAdmin


CustomUser = get_user_model()


class CustomUserAdminTests(TestCase):
    def setUp(self):
        self.admin_user = CustomUser.objects.create_superuser(
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(self.admin_user)

    def test_admin_configuration_exposes_requested_fields(self):
        response = self.client.get(reverse("admin:testapp_customuser_changelist"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            CustomUserAdmin.list_display,
            ("email", "role", "is_verified", "is_active"),
        )
        self.assertEqual(CustomUserAdmin.list_filter, ("role", "is_verified"))
        self.assertEqual(CustomUserAdmin.search_fields, ("email", "username"))

        edit_response = self.client.get(
            reverse("admin:testapp_customuser_change", args=(self.admin_user.pk,))
        )
        self.assertEqual(edit_response.status_code, 200)
        self.assertContains(edit_response, 'name="bio"')
        self.assertContains(edit_response, 'name="birth_date"')
        self.assertContains(edit_response, 'name="is_verified"')

    def test_admin_can_create_regular_user_with_client_default(self):
        response = self.client.post(
            reverse("admin:testapp_customuser_add"),
            {
                "email": "client@example.com",
                "password1": "Strong-test-password-2026",
                "password2": "Strong-test-password-2026",
                "role": CustomUser.Role.CLIENT,
                "is_active": "on",
            },
        )

        self.assertEqual(response.status_code, 302)
        user = CustomUser.objects.get(email="client@example.com")
        self.assertEqual(user.role, CustomUser.Role.CLIENT)
        self.assertFalse(user.is_verified)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_new_user_defaults_to_client_role(self):
        user = CustomUser.objects.create_user(
            email="default@example.com",
            password="test-password",
        )

        self.assertEqual(user.role, CustomUser.Role.CLIENT)
        self.assertFalse(user.is_verified)

    def test_empty_username_is_safe_in_admin_change_form(self):
        request = RequestFactory().get("/admin/testapp/customuser/")
        request.user = self.admin_user
        form_class = admin.site._registry[CustomUser].get_form(
            request, self.admin_user
        )

        self.assertEqual(form_class.base_fields["username"].clean(None), "")


class RoleProtectedEndpointTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin_user = CustomUser.objects.create_user(
            email="admin-role@example.com",
            password="test-password",
            role=CustomUser.Role.ADMIN,
        )
        self.moderator = CustomUser.objects.create_user(
            email="moderator@example.com",
            password="test-password",
            role=CustomUser.Role.MODERATOR,
        )
        self.user = CustomUser.objects.create_user(
            email="user@example.com",
            password="test-password",
            role=CustomUser.Role.USER,
        )

    def test_admin_panel_is_limited_to_admins(self):
        url = reverse("admin-panel")

        for account, expected_status in (
            (self.admin_user, 200),
            (self.moderator, 403),
            (self.user, 403),
        ):
            with self.subTest(role=account.role):
                self.client.force_authenticate(user=account)
                response = self.client.get(url)
                self.assertEqual(response.status_code, expected_status)
                if expected_status == 200:
                    self.assertEqual(
                        response.json(),
                        {"message": "Добро пожаловать в панель администратора!"},
                    )

        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_user_dashboard_is_limited_to_regular_users(self):
        url = reverse("user-dashboard")

        for account, expected_status in (
            (self.admin_user, 403),
            (self.moderator, 403),
            (self.user, 200),
        ):
            with self.subTest(role=account.role):
                self.client.force_authenticate(user=account)
                response = self.client.get(url)
                self.assertEqual(response.status_code, expected_status)
                if expected_status == 200:
                    self.assertEqual(
                        response.json(),
                        {"message": "Личный кабинет пользователя"},
                    )

        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(url).status_code, 403)
