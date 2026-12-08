"""Dry-run or explicitly apply a safe merge of duplicate system categories."""

from collections import defaultdict

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count

from apps.accounts.models import UserSettings
from apps.budgets.models import CategoryBudget
from apps.categories.models import Category, UserCategory
from apps.expenses.models import Expense
from apps.payments.models import Payee


METADATA_FIELDS = ("name", "slug", "icon", "emoji", "color", "is_default", "sort_order")
PREFERENCE_FIELDS = ("hidden", "color_override", "icon_override", "sort_order")


def _reference_counts(category_id):
    return {
        "expenses": Expense.objects.filter(category_id=category_id).count(),
        "budgets": CategoryBudget.objects.filter(category_id=category_id).count(),
        "preferences": UserCategory.objects.filter(category_id=category_id).count(),
        "settings": UserSettings.objects.filter(default_category_id=category_id).count(),
        "payees": Payee.objects.filter(default_category_id=category_id).count(),
    }


def build_merge_plan():
    records = list(
        Category.objects.filter(user__isnull=True, is_default=True, archived_at__isnull=True)
        .order_by("slug", "id")
    )
    grouped = defaultdict(list)
    for category in records:
        grouped[category.slug].append(category)

    plan = []
    for slug, categories in grouped.items():
        if len(categories) < 2:
            continue
        canonical, *duplicates = sorted(categories, key=lambda category: category.pk)
        canonical_preferences = {
            row.user_id: tuple(getattr(row, field) for field in PREFERENCE_FIELDS)
            for row in UserCategory.objects.filter(category_id=canonical.pk)
        }
        for duplicate in duplicates:
            duplicate_preferences = list(UserCategory.objects.filter(category_id=duplicate.pk))
            preference_conflict = any(
                row.user_id in canonical_preferences
                and tuple(getattr(row, field) for field in PREFERENCE_FIELDS)
                != canonical_preferences[row.user_id]
                for row in duplicate_preferences
            )
            budget_conflict = CategoryBudget.objects.filter(
                category_id__in=(canonical.pk, duplicate.pk)
            ).values("user_id", "period_month").annotate(
                category_count=Count("category_id", distinct=True)
            ).filter(category_count__gt=1).exists()
            metadata_conflict = any(
                getattr(canonical, field) != getattr(duplicate, field)
                for field in METADATA_FIELDS
            )
            plan.append({
                "slug": slug,
                "canonical": canonical,
                "duplicate": duplicate,
                "canonical_refs": _reference_counts(canonical.pk),
                "duplicate_refs": _reference_counts(duplicate.pk),
                "budget_conflict": budget_conflict,
                "preference_conflict": preference_conflict,
                "metadata_conflict": metadata_conflict,
            })
    return plan


def _apply_merge(item):
    canonical_id = item["canonical"].pk
    duplicate_id = item["duplicate"].pk
    Expense.objects.filter(category_id=duplicate_id).update(category_id=canonical_id)
    CategoryBudget.objects.filter(category_id=duplicate_id).update(category_id=canonical_id)
    UserSettings.objects.filter(default_category_id=duplicate_id).update(default_category_id=canonical_id)
    Payee.objects.filter(default_category_id=duplicate_id).update(default_category_id=canonical_id)

    duplicate_preferences = list(UserCategory.objects.filter(category_id=duplicate_id))
    for preference in duplicate_preferences:
        existing = UserCategory.objects.filter(
            user_id=preference.user_id, category_id=canonical_id
        ).first()
        if existing:
            preference.delete()
        else:
            UserCategory.objects.filter(
                user_id=preference.user_id, category_id=duplicate_id
            ).update(category_id=canonical_id)

    Category.objects.filter(pk=duplicate_id).delete()
    if any(_reference_counts(duplicate_id).values()):
        raise CommandError(f"References remain for duplicate category ID {duplicate_id}; transaction aborted.")


class Command(BaseCommand):
    help = "Report duplicate default categories; use --apply only after reviewing the dry run."

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply", action="store_true",
            help="Transactionally merge duplicates. Review the dry-run output first.",
        )

    def handle(self, *args, **options):
        plan = build_merge_plan()
        if not plan:
            self.stdout.write("No duplicate active default categories found.")
            return

        for item in plan:
            canonical = item["canonical"]
            duplicate = item["duplicate"]
            self.stdout.write(
                f"{canonical.name} ({item['slug']}): canonical ID {canonical.pk}; "
                f"duplicate ID {duplicate.pk}; refs={item['duplicate_refs']}; "
                f"conflicts: budget={item['budget_conflict']}, "
                f"preference={item['preference_conflict']}, metadata={item['metadata_conflict']}"
            )

        conflicts = [item for item in plan if any((
            item["budget_conflict"], item["preference_conflict"], item["metadata_conflict"]
        ))]
        if options["apply"]:
            if conflicts:
                raise CommandError("Conflicts need manual resolution; no category changes were made.")
            with transaction.atomic():
                for item in plan:
                    _apply_merge(item)
            self.stdout.write(self.style.SUCCESS(f"Merged {len(plan)} duplicate system category record(s)."))
        else:
            self.stdout.write(
                f"Dry run only: {len(plan)} duplicate record(s) would be merged; "
                "no database changes were made. Re-run with --apply only after approval."
            )
