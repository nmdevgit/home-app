"""Pure helpers added in round 7: due filter, meal copy plan, grocery text."""
from __future__ import annotations

from datetime import UTC, date, datetime

from core.repo import GroceryItem, Meal, Task
from ui.grouping import DUE_FILTERS, due_counts, filter_by_due, plan_meal_copy
from views.grocery import list_as_text

TODAY = date(2026, 12, 7)  # a Monday


def _task(tid: str, due: date | None, status: str = "open") -> Task:
    return Task(id=tid, title=tid, notes="", assignee="either", due_date=due,
                recurrence="none", status=status, created_by="u",  # type: ignore[arg-type]
                created_at=datetime.now(UTC), completed_at=None)


def test_due_counts_and_filter_cover_every_bucket() -> None:
    tasks = [_task("a", date(2026, 12, 1)), _task("b", TODAY), _task("c", date(2026, 12, 9)),
             _task("d", date(2027, 2, 1)), _task("e", None), _task("f", date(2026, 12, 2))]
    assert due_counts(tasks, TODAY) == {"overdue": 2, "today": 1, "week": 1, "later": 1, "none": 1}
    assert {k for k, _ in DUE_FILTERS} == set(due_counts(tasks, TODAY))
    assert [t.id for t in filter_by_due(tasks, TODAY, "overdue")] == ["a", "f"]
    assert len(filter_by_due(tasks, TODAY, "all")) == len(filter_by_due(tasks, TODAY, None)) == 6
    assert filter_by_due(tasks, TODAY, "nonsense") == []


def _meal(day: date, title: str, slot: str = "dinner", ing: str = "") -> Meal:
    return Meal("m", day, slot, title, ing, "u", datetime.now(UTC))  # type: ignore[arg-type]


def test_meal_copy_shifts_a_week_and_never_duplicates() -> None:
    last = [_meal(date(2026, 11, 30), "Pasta", ing="pasta\nsauce"),
            _meal(date(2026, 12, 1), "Curry"), _meal(date(2026, 11, 30), "Toast", "breakfast")]
    plan = plan_meal_copy(last, [])
    assert plan == [(date(2026, 12, 7), "Toast", "", "breakfast"),
                    (date(2026, 12, 7), "Pasta", "pasta\nsauce", "dinner"),
                    (date(2026, 12, 8), "Curry", "", "dinner")]
    already = [_meal(date(2026, 12, 7), "  pasta ")]  # same day+slot, different case/spacing
    assert [p[1] for p in plan_meal_copy(last, already)] == ["Toast", "Curry"]
    assert plan_meal_copy(last, [_meal(d, t, s) for d, t, _i, s in plan]) == []  # idempotent
    assert plan_meal_copy([], []) == []


def _item(name: str, cat: str, qty: str = "", checked: bool = False) -> GroceryItem:
    return GroceryItem(id=name, name=name, quantity=qty, checked=checked, added_by="u",
                       created_at=datetime.now(UTC), category=cat)  # type: ignore[arg-type]


def test_grocery_text_groups_by_aisle_and_skips_the_trolley() -> None:
    items = [_item("milk", "dairy", "2"), _item("apples", "produce"), _item("bread", "bakery"),
             _item("eggs", "dairy", checked=True), _item("500g mince", "meat")]
    text = list_as_text(items)
    assert text.splitlines()[0] == "Shopping list"
    assert text.index("Fruit & veg") < text.index("Dairy") < text.index("Bakery")
    assert "- milk (2)" in text and "- apples" in text and "(" not in "- apples"
    assert "eggs" not in text  # already in the trolley
    assert list_as_text([_item("eggs", "dairy", checked=True)]) == ""
    assert list_as_text([]) == ""
