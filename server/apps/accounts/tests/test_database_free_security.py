"""Database-free validation and authentication boundary tests."""

from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIRequestFactory

from apps.accounts.authentication import SignedBearerAuthentication
from apps.accounts.permissions import IsActiveAccount
from apps.accounts.serializers import (
    ForgotPasswordSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    SettingsSerializer,
)
from apps.accounts.validators import validate_indian_phone


class AccountValidationTests(SimpleTestCase):
    def test_registration_rejects_malformed_email_and_phone_without_database(self):
        email = RegisterSerializer(data={
            "full_name": "Example Person",
            "email": "not-an-email",
            "phone": "+123",
            "password": "long test password 123",
            "confirm_password": "long test password 123",
        })

        self.assertFalse(email.is_valid())
        self.assertIn("email", email.errors)

        with self.assertRaises(DjangoValidationError):
            validate_indian_phone("+123")

    def test_registration_rejects_password_mismatch(self):
        serializer = RegisterSerializer()

        with self.assertRaisesMessage(serializers.ValidationError, "Passwords do not match."):
            serializer.validate({
                "email": "person@example.test",
                "full_name": "Example Person",
                "password": "different password A1",
                "confirm_password": "different password B1",
            })

    def test_reset_password_rejects_mismatch(self):
        serializer = ResetPasswordSerializer()

        with self.assertRaisesMessage(serializers.ValidationError, "Passwords do not match."):
            serializer.validate({
                "token": "opaque-reset-token",
                "password": "new password A1",
                "confirm_password": "new password B1",
            })

    def test_forgot_password_normalizes_email(self):
        serializer = ForgotPasswordSerializer(data={"email": "  PERSON@Example.Test "})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["email"], "person@example.test")

    def test_settings_rejects_unsupported_currency_and_threshold(self):
        serializer = SettingsSerializer(data={"currency": "USD", "budget_alert_threshold": 101})

        self.assertFalse(serializer.is_valid())
        self.assertIn("currency", serializer.errors)
        self.assertIn("budget_alert_threshold", serializer.errors)


class ActiveAccountPermissionTests(SimpleTestCase):
    def test_permission_requires_authenticated_active_user(self):
        permission = IsActiveAccount()
        request = SimpleNamespace(user=SimpleNamespace(is_authenticated=False, is_active=True))
        self.assertFalse(permission.has_permission(request, None))

        request.user = SimpleNamespace(is_authenticated=True, is_active=False)
        self.assertFalse(permission.has_permission(request, None))

        request.user = SimpleNamespace(is_authenticated=True, is_active=True)
        self.assertTrue(permission.has_permission(request, None))


class SignedBearerAuthenticationTests(SimpleTestCase):
    def setUp(self):
        self.auth = SignedBearerAuthentication()
        self.factory = APIRequestFactory()

    def test_missing_or_other_scheme_is_not_claimed(self):
        self.assertIsNone(self.auth.authenticate(self.factory.get("/")))
        self.assertIsNone(self.auth.authenticate(self.factory.get("/", HTTP_AUTHORIZATION="Basic abc")))

    def test_malformed_bearer_header_is_rejected(self):
        request = self.factory.get("/", HTTP_AUTHORIZATION="Bearer")

        with self.assertRaises(AuthenticationFailed):
            self.auth.authenticate(request)

    def test_invalid_signature_is_rejected_without_database(self):
        request = self.factory.get("/", HTTP_AUTHORIZATION="Bearer invalid.signature")

        with patch("apps.accounts.authentication.authenticate_access_token", return_value=None):
            with self.assertRaisesMessage(AuthenticationFailed, "Access token is invalid, expired, or revoked."):
                self.auth.authenticate(request)
