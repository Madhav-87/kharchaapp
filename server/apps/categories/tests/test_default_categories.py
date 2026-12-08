from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from apps.categories.selectors import list_categories
from scripts import seed_categories


def category(pk, *, user_id=None, is_default=True, slug="food", name="Food"):
    return SimpleNamespace(
        pk=pk, id=pk, public_id=f"category-{pk}", user_id=user_id,
        is_default=is_default, slug=slug, name=name, sort_order=pk,
        user_category_preference=None,
    )


class DefaultCategoryInitializationTests(SimpleTestCase):
    @patch("apps.categories.models.Category.objects")
    def test_repeated_initialization_does_not_create_a_second_default(self, manager):
        with patch.object(
            seed_categories, "DEFAULT_CATEGORIES",
            (("Food", "food", "utensils", None, "#F59E0B"),),
        ):
            manager.filter.return_value.exists.side_effect = (False, True)
            first_run = seed_categories.ensure_default_categories()
            second_run = seed_categories.ensure_default_categories()

        self.assertEqual(first_run, 1)
        self.assertEqual(second_run, 0)
        manager.create.assert_called_once()
        self.assertEqual(
            manager.filter.call_args.kwargs,
            {"user__isnull": True, "is_default": True, "slug": "food"},
        )


class CategorySelectorDuplicateTests(SimpleTestCase):
    @patch("apps.categories.selectors.UserCategory.objects.filter", return_value=[])
    @patch("apps.categories.selectors.Category.objects.filter")
    def test_only_duplicate_default_system_rows_are_collapsed(self, category_filter, _preferences):
        canonical = category(1)
        duplicate = category(11)
        custom_same_name = category(21, user_id=7, is_default=False)
        global_non_default = category(31, user_id=None, is_default=False)
        category_filter.return_value.order_by.return_value = [
            canonical, duplicate, custom_same_name, global_non_default,
        ]

        result = list_categories(SimpleNamespace(pk=7), include_hidden=True)

        self.assertEqual([item.pk for item in result], [1, 21, 31])
