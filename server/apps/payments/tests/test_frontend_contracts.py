"""Database-free checks for frontend-facing OAuth, payee, and payment contracts."""

from django.test import SimpleTestCase
from django.urls import resolve, reverse

from apps.accounts.serializers import GoogleLoginSerializer, SettingsSerializer
from apps.notifications.serializers import NotificationReadSerializer
from apps.payments.serializers import PayeeCreateSerializer, PayeeUpdateSerializer, PaymentInitiateSerializer
from apps.support.serializers import DeleteAccountSerializer, IssueReportCreateSerializer


class FrontendApiContractTests(SimpleTestCase):
    def test_documented_frontend_routes_resolve(self):
        self.assertEqual(reverse("auth-google"), "/api/v1/auth/google/")
        self.assertEqual(reverse("payee-list-create"), "/api/v1/payees/")
        self.assertEqual(
            reverse("payee-detail", kwargs={"public_id": "5ecf2cc1-4120-49d2-9b8f-3de0b8233fa7"}),
            "/api/v1/payees/5ecf2cc1-4120-49d2-9b8f-3de0b8233fa7/",
        )
        for route in (
            "/api/v1/users/me/",
            "/api/v1/settings/",
            "/api/v1/settings/privacy/",
            "/api/v1/notifications/",
            "/api/v1/notifications/read-all/",
            "/api/v1/support/issues/",
        ):
            self.assertIsNotNone(resolve(route))

    def test_google_sign_in_accepts_the_identity_token_field(self):
        serializer = GoogleLoginSerializer(data={"id_token": "opaque-provider-token"})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["id_token"], "opaque-provider-token")

    def test_payee_create_and_update_contract_fields(self):
        create = PayeeCreateSerializer(data={"name": "Alex", "upi_id": "alex@bank", "is_favorite": True})
        self.assertTrue(create.is_valid(), create.errors)
        update = PayeeUpdateSerializer(data={"is_favorite": False}, partial=True)
        self.assertTrue(update.is_valid(), update.errors)

    def test_payment_accepts_saved_payee_id_or_direct_recipient_details(self):
        shared = {"amount_paise": 100, "category_public_id": "5ecf2cc1-4120-49d2-9b8f-3de0b8233fa7"}
        saved = PaymentInitiateSerializer(data={**shared, "payee_public_id": "5ecf2cc1-4120-49d2-9b8f-3de0b8233fa7"})
        direct = PaymentInitiateSerializer(data={**shared, "payee_name": "Alex", "payee_upi_id": "alex@bank"})
        invalid = PaymentInitiateSerializer(data=shared)
        self.assertTrue(saved.is_valid(), saved.errors)
        self.assertTrue(direct.is_valid(), direct.errors)
        self.assertFalse(invalid.is_valid())

    def test_settings_notification_support_and_privacy_payloads(self):
        settings = SettingsSerializer(data={
            "monthly_budget_paise": 100000,
            "budget_alert_threshold": 80,
            "push_enabled": False,
            "notify_budget_alerts": True,
            "notify_payment_updates": True,
            "notify_system": True,
        }, partial=True)
        notification = NotificationReadSerializer(data={"is_read": True})
        support = IssueReportCreateSerializer(data={"subject": "Question", "description": "Details"})
        deletion = DeleteAccountSerializer(data={"confirm": True})
        for serializer in (settings, notification, support, deletion):
            self.assertTrue(serializer.is_valid(), serializer.errors)
