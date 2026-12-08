from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from apps.budgets.alerts import _evaluate_one
from apps.notifications.currency import format_paise_as_rupees
from apps.notifications.models import Notification
from apps.notifications.services import record_budget_updated, record_payment_status_notification


class PaiseFormattingTests(SimpleTestCase):
    def test_formats_rupees_and_paise_with_indian_grouping(self):
        self.assertEqual(format_paise_as_rupees(60_000), "₹600")
        self.assertEqual(format_paise_as_rupees(100_000), "₹1,000")
        self.assertEqual(format_paise_as_rupees(60_050), "₹600.50")
        self.assertEqual(format_paise_as_rupees(10_000_000), "₹1,00,000")


class BudgetUpdatedNotificationFormattingTests(SimpleTestCase):
    @patch("apps.notifications.services.create_notification")
    def test_category_budget_update_formats_amount_and_preserves_paise_data(self, create_notification):
        category = SimpleNamespace(name="Education", public_id="category-uuid")

        record_budget_updated(
            SimpleNamespace(), period_month=date(2026, 12, 1), limit_paise=60_000,
            category=category,
        )

        kwargs = create_notification.call_args.kwargs
        self.assertEqual(kwargs["body"], "Your education category budget for December 2026 is ₹600.")
        self.assertEqual(kwargs["data"]["limit_paise"], 60_000)

    @patch("apps.notifications.services.create_notification")
    def test_monthly_budget_update_formats_amount_and_preserves_paise_data(self, create_notification):
        record_budget_updated(
            SimpleNamespace(), period_month=date(2026, 12, 1), limit_paise=100_000,
        )

        kwargs = create_notification.call_args.kwargs
        self.assertEqual(kwargs["body"], "Your monthly budget for December 2026 is ₹1,000.")
        self.assertEqual(kwargs["data"]["limit_paise"], 100_000)


class BudgetAlertNotificationFormattingTests(SimpleTestCase):
    @patch("apps.budgets.alerts._create_notification", return_value=object())
    def test_threshold_alert_formats_category_and_monthly_values_without_changing_data(self, create_notification):
        for title_prefix, identifier, budget_public_id in (
            ("Education budget", "category:budget-uuid", "budget-uuid"),
            ("Monthly budget", "monthly:2026-12-01", None),
        ):
            with self.subTest(scope=title_prefix):
                create_notification.reset_mock(return_value=True)
                _evaluate_one(
                    SimpleNamespace(), month=date(2026, 12, 1), spent=48_050,
                    limit=60_050, threshold=80, identifier=identifier,
                    title_prefix=title_prefix, budget_public_id=budget_public_id,
                )

                kwargs = create_notification.call_args.kwargs
                self.assertEqual(
                    kwargs["body"],
                    "You have spent ₹480.50 of your ₹600.50 budget for December 2026.",
                )
                self.assertEqual(kwargs["data"]["spent_paise"], 48_050)
                self.assertEqual(kwargs["data"]["limit_paise"], 60_050)
                self.assertEqual(kwargs["data"]["budget_public_id"], budget_public_id)

    @patch("apps.budgets.alerts._create_notification", return_value=object())
    def test_exceeded_alert_formats_both_amounts(self, create_notification):
        _evaluate_one(
            SimpleNamespace(), month=date(2026, 12, 1), spent=100_000,
            limit=60_000, threshold=80, identifier="monthly:2026-12-01",
            title_prefix="Monthly budget", budget_public_id=None,
        )

        kwargs = create_notification.call_args.kwargs
        self.assertEqual(
            kwargs["body"],
            "You have spent ₹1,000 against your ₹600 budget for December 2026.",
        )
        self.assertEqual(kwargs["data"]["spent_paise"], 100_000)
        self.assertEqual(kwargs["data"]["limit_paise"], 60_000)
        self.assertEqual(kwargs["notification_type"], Notification.Type.BUDGET_EXCEEDED)


class PaymentNotificationFormattingTests(SimpleTestCase):
    @patch("apps.notifications.services.create_notification")
    def test_payment_success_formats_amount_as_rupees(self, create_notification):
        payment = SimpleNamespace(
            user=SimpleNamespace(),
            public_id="pay-uuid",
            status="successful",
            amount_paise=60_050,
            payee_name="Campus Canteen",
            failure_reason=None,
        )

        record_payment_status_notification(payment)

        kwargs = create_notification.call_args.kwargs
        self.assertEqual(
            kwargs["body"],
            "Your payment of ₹600.50 to Campus Canteen was verified.",
        )
