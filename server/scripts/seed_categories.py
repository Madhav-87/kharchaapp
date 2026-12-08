"""Idempotently ensure the standard system expense categories exist."""

import os
import sys
from pathlib import Path

DEFAULT_CATEGORIES = (
    ("Food", "food", "utensils", "🍔", "#F59E0B"),
    ("Transport", "transport", "bus", "🚌", "#3B82F6"),
    ("Education", "education", "book-open", "📚", "#6366F1"),
    ("Shopping", "shopping", "shopping-bag", "🛍", "#EC4899"),
    ("Entertainment", "entertainment", "gamepad-2", "🎮", "#8B5CF6"),
    ("Bills", "bills", "lightbulb", "💡", "#EAB308"),
    ("Hostel/Rent", "hostel-rent", "home", "🏠", "#14B8A6"),
    ("Healthcare", "healthcare", "heart-pulse", "❤️", "#EF4444"),
    ("Recharge", "recharge", "smartphone", "📱", "#06B6D4"),
    ("Other", "other", "plus", "＋", "#6B7280"),
)


def ensure_default_categories():
    from apps.categories.models import Category

    created = 0
    for sort_order, (name, slug, icon, emoji, color) in enumerate(DEFAULT_CATEGORIES, start=1):
        exists = Category.objects.filter(
            user__isnull=True, is_default=True, slug=slug
        ).exists()
        if exists:
            continue
        Category.objects.create(
            user=None,
            name=name,
            slug=slug,
            icon=icon,
            emoji=emoji,
            color=color,
            is_default=True,
            sort_order=sort_order,
        )
        created += 1
    return created


def main():
    project_root = str(Path(__file__).resolve().parents[1])
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()
    count = ensure_default_categories()
    print(f"Created {count} missing default categor{'y' if count == 1 else 'ies'}.")


if __name__ == "__main__":
    main()
