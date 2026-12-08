from datetime import date, datetime, timezone

from django.test import SimpleTestCase

from apps.budgets.selectors import ist_month_utc_bounds
from apps.expenses.services import _ist_month


class IstMonthBoundsTests(SimpleTestCase):
    def test_ist_month_utc_bounds_roll_over_at_1830_utc(self):
        start_utc, end_utc = ist_month_utc_bounds(date(2026, 12, 15))
        self.assertEqual(start_utc, datetime(2026, 11, 30, 18, 30, tzinfo=timezone.utc))
        self.assertEqual(end_utc, datetime(2026, 12, 31, 18, 30, tzinfo=timezone.utc))

    def test_ist_month_utc_bounds_handle_december_year_boundary(self):
        start_utc, end_utc = ist_month_utc_bounds(date(2026, 12, 1))
        self.assertEqual(start_utc.year, 2026)
        self.assertEqual(end_utc.year, 2026)
        jan_start, jan_end = ist_month_utc_bounds(date(2027, 1, 1))
        self.assertEqual(jan_start, end_utc)
        self.assertEqual(jan_end, datetime(2027, 1, 31, 18, 30, tzinfo=timezone.utc))

    def test_expense_ist_month_maps_utc_evening_to_next_ist_month(self):
        self.assertEqual(
            _ist_month(datetime(2026, 11, 30, 18, 29, 59, tzinfo=timezone.utc)),
            date(2026, 11, 1),
        )
        self.assertEqual(
            _ist_month(datetime(2026, 11, 30, 18, 30, 0, tzinfo=timezone.utc)),
            date(2026, 12, 1),
        )
