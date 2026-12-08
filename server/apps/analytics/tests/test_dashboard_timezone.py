from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from apps.analytics import selectors


class IstTodayTests(SimpleTestCase):
    @patch("django.utils.timezone.now")
    def test_utc_date_rollover_uses_the_ist_calendar_day(self, now):
        now.return_value = datetime(2026, 12, 3, 23, 59, tzinfo=timezone.utc)
        self.assertEqual(selectors.ist_today(), date(2026, 12, 4))

    @patch("django.utils.timezone.now")
    def test_ist_day_rollover_is_at_1830_utc(self, now):
        now.return_value = datetime(2026, 12, 4, 18, 29, tzinfo=timezone.utc)
        self.assertEqual(selectors.ist_today(), date(2026, 12, 4))
        now.return_value = datetime(2026, 12, 4, 18, 30, tzinfo=timezone.utc)
        self.assertEqual(selectors.ist_today(), date(2026, 12, 5))


class DashboardDateConsistencyTests(SimpleTestCase):
    @patch("apps.analytics.selectors.Expense.objects.filter")
    @patch("apps.analytics.selectors.MonthlyBudgetUsage.objects.filter")
    @patch("apps.analytics.selectors.CategoryBudgetUsage.objects.filter")
    @patch("apps.analytics.selectors.CategorySpendMonthly.objects.filter")
    @patch("apps.analytics.selectors.DailySpend.objects.filter")
    @patch("apps.analytics.selectors.ist_today", return_value=date(2026, 12, 4))
    def test_daily_monthly_and_category_totals_include_same_ist_day(
        self, _today, daily_filter, category_filter, category_budget_filter,
        monthly_budget_filter, _expense_filter,
    ):
        user = SimpleNamespace(pk=9)
        category = SimpleNamespace(
            public_id="category-uuid", name="Food", icon="utensils", emoji=None,
            color="#F59E0B",
        )
        daily_row = SimpleNamespace(day=date(2026, 12, 4), total_paise=10_000, txn_count=1)

        recent_days = Mock()
        recent_days.order_by.return_value = [daily_row]
        month_days = Mock()
        month_days.aggregate.return_value = {"total": 10_000, "count": 1}
        daily_filter.side_effect = lambda **filters: (
            recent_days if "day__gte" in filters and filters["day__gte"] == date(2026, 11, 28)
            else month_days
        )

        category_row = SimpleNamespace(
            category=category, total_paise=10_000, txn_count=1,
        )
        category_filter.return_value.select_related.return_value.order_by.return_value = [category_row]
        category_budget_filter.return_value.select_related.return_value.order_by.return_value = []
        monthly_budget_filter.return_value.first.return_value = None
        _expense_filter.return_value.select_related.return_value.order_by.return_value = []

        result = selectors.get_dashboard(user, days=7)

        self.assertEqual(result["date"], date(2026, 12, 4))
        self.assertEqual(result["summary"]["month_spent_paise"], 10_000)
        self.assertEqual(result["daily_trend"][-1]["total_paise"], 10_000)
        self.assertEqual(result["category_breakdown"][0]["total_paise"], 10_000)
        self.assertEqual(result["category_breakdown"][0]["share_percent"], 100.0)
        month_filter_kwargs = daily_filter.call_args_list[1].kwargs
        self.assertEqual(month_filter_kwargs["day__gte"], date(2026, 12, 1))
        self.assertEqual(month_filter_kwargs["day__lt"], date(2027, 1, 1))
