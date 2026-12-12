"""Single source of truth for navigation url_paths, so signed-in and signed-out navs can't drift."""
from __future__ import annotations

from collections.abc import Callable

# (group, title, icon, url_path, module name in views/). First entry is the default page.
PAGES: tuple[tuple[str, str, str, str, str], ...] = (
    ("", "Today", ":material/today:", "today", "dashboard"),
    ("", "Tasks", ":material/task_alt:", "tasks", "tasks"),
    ("", "Grocery", ":material/shopping_basket:", "grocery", "grocery"),
    ("", "Calendar", ":material/calendar_month:", "calendar", "events"),
    ("", "More", ":material/grid_view:", "more", "more"),
    ("More", "Meals", ":material/restaurant:", "meals", "meals"),
    ("More", "Expenses", ":material/payments:", "expenses", "expenses"),
    ("More", "Notes", ":material/sticky_note_2:", "notes", "notes"),
    ("More", "Search", ":material/search:", "search", "search"),
    ("More", "Activity", ":material/history:", "activity", "activity"),
    ("More", "Stats", ":material/bar_chart:", "stats", "stats"),
    ("More", "Archive", ":material/inventory_2:", "archive", "archive"),
    ("More", "Settings", ":material/settings:", "settings", "settings"),
)


PAGES_KEY = "_nav_pages"
APP_VERSION = "r9-aisle-dropdowns"  # shown on the More page so you can tell which build is live


def url_paths() -> list[str]:
    return [p[3] for p in PAGES]


def login_stub(render: Callable[[], None], url_path: str) -> Callable[[], None]:
    """A distinct function object per path (Streamlit hashes callables; duplicates collide)."""
    def page() -> None:
        render()
    page.__name__ = f"login_{url_path}"
    page.__qualname__ = page.__name__
    return page


# Bottom tab bar entries (url_path); everything else is reached from the More hub.
TABS: tuple[str, ...] = ("today", "tasks", "grocery", "calendar", "more")


def more_links() -> list[tuple[str, str, str]]:
    return [(p[3], p[1], p[2]) for p in PAGES if p[3] not in TABS]
