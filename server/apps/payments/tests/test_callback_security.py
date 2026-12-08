"""Database-free payment callback and UPI input tests."""

import hashlib
import hmac
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from django.test import SimpleTestCase, override_settings
from rest_framework.exceptions import AuthenticationFailed

from apps.payments.callbacks import CallbackIntegrationUnavailable, verify_callback_signature
from apps.payments.models import Payment
from apps.payments.serializers import PaymentInitiateSerializer, VerifiedPaymentCallbackSerializer
from apps.payments.upi import build_upi_intent


class CallbackSignatureTests(SimpleTestCase):
    def test_valid_hmac_and_sha256_header_prefix(self):
        body = b'{"reference_code":"SF123","status":"failed"}'
        signature = hmac.new(b"test-secret", body, hashlib.sha256).hexdigest()

        with override_settings(UPI_CALLBACK_SECRET="test-secret"):
            self.assertTrue(verify_callback_signature(body, signature))
            self.assertTrue(verify_callback_signature(body, "sha256=" + signature.upper()))

    def test_body_tampering_missing_and_invalid_signatures_fail(self):
        body = b'{"status":"failed"}'
        signature = hmac.new(b"test-secret", body, hashlib.sha256).hexdigest()
        with override_settings(UPI_CALLBACK_SECRET="test-secret"):
            with self.assertRaises(AuthenticationFailed):
                verify_callback_signature(body + b" ", signature)
            with self.assertRaises(AuthenticationFailed):
                verify_callback_signature(body, "")
            with self.assertRaises(AuthenticationFailed):
                verify_callback_signature(body, "not-a-signature")

    def test_unconfigured_secret_fails_closed(self):
        with override_settings(UPI_CALLBACK_SECRET=""):
            with self.assertRaises(CallbackIntegrationUnavailable):
                verify_callback_signature(b"{}", "signature")


class CallbackSerializerTests(SimpleTestCase):
    def test_success_requires_transaction_reference(self):
        serializer = VerifiedPaymentCallbackSerializer(data={
            "reference_code": "SF123",
            "status": Payment.Status.SUCCESSFUL,
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("upi_txn_ref", serializer.errors)

    def test_failed_callback_may_omit_transaction_reference(self):
        serializer = VerifiedPaymentCallbackSerializer(data={
            "reference_code": "SF123",
            "status": Payment.Status.FAILED,
            "failure_reason": "declined",
        })

        self.assertTrue(serializer.is_valid(), serializer.errors)


class PaymentInputAndIntentTests(SimpleTestCase):
    def test_initiation_requires_saved_payee_or_complete_recipient(self):
        serializer = PaymentInitiateSerializer(data={
            "amount_paise": 100,
            "category_public_id": "e9971ec1-e2c7-4494-91d2-46d1623c7b7b",
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("payee_public_id", serializer.errors)

    def test_intent_encodes_amount_and_recipient(self):
        payment = SimpleNamespace(
            amount_paise=12345,
            payee_upi_id="person@example",
            payee_name="Example Person",
            currency="INR",
            reference_code="SF123",
            note="Lunch & tea",
        )

        intent = urlparse(build_upi_intent(payment))
        params = parse_qs(intent.query)

        self.assertEqual((intent.scheme, intent.netloc, intent.path), ("upi", "pay", ""))
        self.assertEqual(params["am"], ["123.45"])
        self.assertEqual(params["pa"], ["person@example"])
        self.assertEqual(params["tr"], ["SF123"])
        self.assertEqual(params["tn"], ["Lunch & tea"])
