from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import UUID

from django.test import SimpleTestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.expenses.models import Expense
from apps.expenses.services import create_manual_expense
from apps.expenses.views import ExpenseListCreateView


CATEGORY_PUBLIC_ID = UUID("5ecf2cc1-4120-49d2-9b8f-3de0b8233fa7")


class CreateManualExpenseServiceTests(SimpleTestCase):
    def test_refreshes_database_timestamp_and_evaluates_budget_for_persisted_month(self):
        persisted_timestamp = datetime(2026, 12, 3, 12, 30, tzinfo=timezone.utc)
        category = SimpleNamespace(pk=42)
        expense = SimpleNamespace(expense_at=None)
        expense.refresh_from_db = Mock(
            side_effect=lambda fields: setattr(expense, "expense_at", persisted_timestamp)
        )
        values = {
            "title": "Books",
            "amount_paise": 60_000,
            "category_public_id": CATEGORY_PUBLIC_ID,
            "method": Expense.Method.UPI,
            "status": Expense.Status.PAID,
        }

        # Invoke the wrapped service body so this database-free test does not
        # open the configured MySQL connection.
        with (
            patch("apps.expenses.services._category_for_user", return_value=category) as resolve_category,
            patch("apps.expenses.services._payee_for_user", return_value=None),
            patch("apps.expenses.services.Expense.objects.create", return_value=expense) as create,
            patch("apps.expenses.services.evaluate_budget_alerts") as evaluate_alerts,
        ):
            result = create_manual_expense.__wrapped__(SimpleNamespace(pk=7), values)

        self.assertIs(result, expense)
        resolve_category.assert_called_once_with(SimpleNamespace(pk=7), CATEGORY_PUBLIC_ID)
        create.assert_called_once()
        self.assertEqual(create.call_args.kwargs["amount_paise"], 60_000)
        self.assertIs(create.call_args.kwargs["category"], category)
        expense.refresh_from_db.assert_called_once_with(fields=["expense_at"])
        evaluate_alerts.assert_called_once_with(
            create.call_args.kwargs["user"], datetime(2026, 12, 1).date(), category_ids=[42]
        )

    def test_budget_alert_failure_propagates_and_atomic_service_wrapper_remains(self):
        expense = SimpleNamespace(expense_at=None)
        expense.refresh_from_db = Mock(
            side_effect=lambda fields: setattr(
                expense, "expense_at", datetime(2026, 12, 3, tzinfo=timezone.utc)
            )
        )
        category = SimpleNamespace(pk=42)
        with (
            patch("apps.expenses.services._category_for_user", return_value=category),
            patch("apps.expenses.services._payee_for_user", return_value=None),
            patch("apps.expenses.services.Expense.objects.create", return_value=expense),
            patch("apps.expenses.services.evaluate_budget_alerts", side_effect=RuntimeError("alert failure")),
        ):
            with self.assertRaisesRegex(RuntimeError, "alert failure"):
                create_manual_expense.__wrapped__(SimpleNamespace(pk=7), {
                    "title": "Books",
                    "amount_paise": 60_000,
                    "category_public_id": CATEGORY_PUBLIC_ID,
                })

        # The public service remains decorated with transaction.atomic. Django
        # rolls back the insertion when an exception escapes this boundary.
        self.assertTrue(hasattr(create_manual_expense, "__wrapped__"))


class ExpenseCreateViewTests(SimpleTestCase):
    def test_successful_create_returns_http_201_and_paise_payload(self):
        user = SimpleNamespace(is_authenticated=True, is_active=True, pk=7)
        expense = SimpleNamespace(public_id="expense-uuid")
        factory = APIRequestFactory()
        request = factory.post(
            "/api/v1/expenses/",
            {
                "title": "Books",
                "amount_paise": 60_000,
                "category_public_id": str(CATEGORY_PUBLIC_ID),
                "method": "upi",
                "status": "paid",
            },
            format="json",
        )
        force_authenticate(request, user=user)

        with (
            patch("apps.expenses.views.services.create_manual_expense", return_value=expense) as create,
            patch("apps.expenses.views.selectors.get_expense", return_value=expense),
            patch("apps.expenses.views.ExpenseSerializer") as serializer,
        ):
            serializer.return_value.data = {"public_id": "expense-uuid", "amount_paise": 60_000}
            response = ExpenseListCreateView.as_view()(request)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["data"]["amount_paise"], 60_000)
        self.assertEqual(create.call_args.args[1]["amount_paise"], 60_000)
        self.assertEqual(create.call_args.args[1]["category_public_id"], CATEGORY_PUBLIC_ID)
