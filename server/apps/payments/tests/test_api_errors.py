"""Database-free API error response tests."""

from django.test import SimpleTestCase
from rest_framework import exceptions
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from apps.payments.callbacks import CallbackIntegrationUnavailable
from apps.payments.services import IdempotencyConflict, PaymentStateConflict
from common.exceptions import api_exception_handler


class ApiExceptionHandlerTests(SimpleTestCase):
    def setUp(self):
        self.context = {"request": APIRequestFactory().get("/"), "view": APIView()}

    def test_untrusted_api_exception_detail_is_not_exposed(self):
        response = api_exception_handler(
            exceptions.APIException("secret token leaked", code="secret_code"), self.context
        )

        self.assertEqual(response.status_code, 500)
        self.assertNotIn("secret token leaked", str(response.data))
        self.assertNotIn("secret_code", str(response.data))
        self.assertEqual(response.data["error"]["code"], "REQUEST_FAILED")
        self.assertEqual(response.data["error"]["message"], "The request could not be completed.")

    def test_known_public_payment_exception_messages_are_preserved(self):
        for exc in (CallbackIntegrationUnavailable(), IdempotencyConflict(), PaymentStateConflict()):
            with self.subTest(exception=type(exc).__name__):
                response = api_exception_handler(exc, self.context)
                self.assertEqual(response.data["error"]["message"], str(exc.detail))

    def test_validation_errors_use_safe_envelope(self):
        response = api_exception_handler(
            exceptions.ValidationError({"amount": ["Must be positive."]}), self.context
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "INVALID_REQUEST")
        self.assertEqual(response.data["error"]["fields"]["amount"], ["Must be positive."])
