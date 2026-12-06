"""Round 7 UI behaviour: due filter, reschedule, bulk move, empty-state buttons, copy helpers."""
from __future__ import annotations

from datetime import date, timedelta

from streamlit.testing.v1 import AppTest

TODAY = date(2025, 1, 1)  # tests/conftest.py pins core.clock.today() to this day


def _script() -> None:
    from datetime import timedelta

    import streamlit as st

    from core import clock
    from tests.ui_fake import FakeRepo
    from views import dashboard, grocery, meals, tasks

    if "repo" not in st.session_state:
        repo = FakeRepo()
        today = clock.today()
        repo.add_task("Late one", "nick", today - timedelta(days=3),
                      notes="call the plumber\nbring cash")
        repo.add_task("Late two", "natalie", today - timedelta(days=1))
        repo.add_task("Due now", "nick", today)
        repo.add_task("Soon", "either", today + timedelta(days=3))
        repo.add_task("Someday")
        repo.add_grocery("Milk", "2", "dairy")
        repo.add_grocery("Apples", "", "produce")
        repo.add_meal(today - timedelta(days=7), "Pasta", "pasta\nsauce")
        st.session_state["repo"] = repo
        st.session_state["me"] = "nick"
    {"tasks": tasks, "dashboard": dashboard, "grocery": grocery,
     "meals": meals}[st.session_state["page"]].render()


def _run(page: str) -> AppTest:
    at = AppTest.from_function(_script, default_timeout=20)
    at.session_state["page"] = page
    return at.run()


def _by_title(at: AppTest, title: str):  # type: ignore[no-untyped-def]
    return next(t for t in at.session_state["repo"].tasks.values() if t.title == title)


def test_due_filter_offers_only_buckets_that_have_tasks_with_counts() -> None:
    at = _run("tasks")
    assert not at.exception
    # labels carry live counts; there is no 'Later' chip because no task is that far out
    assert at.button_group(key="t_due").options == [
        "All (5)", "Overdue (2)", "Today (1)", "This week (1)", "No date (1)"]


def test_due_filter_narrows_the_list() -> None:
    at = _run("tasks")
    at.button_group(key="t_due").set_value("overdue").run()
    titles = [c.label for c in at.checkbox if c.key and c.key.startswith("tasks_chk_")]
    assert sorted(titles) == ["Late one", "Late two"]


def test_note_first_line_is_visible_on_the_card() -> None:
    at = _run("tasks")
    assert any("call the plumber" in c.value for c in at.caption)
    assert not any("bring cash" in c.value for c in at.caption)  # only the first line


def test_reschedule_chip_moves_a_task_and_hides_its_current_day() -> None:
    at = _run("tasks")
    task = _by_title(at, "Due now")
    assert not [b for b in at.button if b.key == f"mv_tasks_{task.id}_0"]  # already today
    at.button(key=f"mv_tasks_{task.id}_1").click().run()
    assert _by_title(at, "Due now").due_date == TODAY + timedelta(days=1)
    assert not at.exception


def test_move_all_overdue_to_today_replaces_their_dates() -> None:
    at = _run("tasks")
    at.button(key="mvall_tasks").click().run()
    assert _by_title(at, "Late one").due_date == TODAY
    assert _by_title(at, "Late two").due_date == TODAY
    assert _by_title(at, "Soon").due_date == TODAY + timedelta(days=3)  # untouched
    assert not [b for b in at.button if b.key == "mvall_tasks"]  # nothing overdue any more


def test_today_page_keeps_working_with_two_columns_and_overdue_bar() -> None:
    at = _run("dashboard")
    assert not at.exception and not at.error
    assert [b for b in at.button if b.key == "mvall_today"]
    at.button(key="mvall_today").click().run()
    assert _by_title(at, "Late one").due_date == TODAY


def test_empty_task_list_offers_a_real_button() -> None:
    at = _run("tasks")
    for task in list(at.session_state["repo"].tasks.values()):
        at.session_state["repo"].archive_task(task.id)
    at.run()
    assert [b for b in at.button if b.key == "cta_tasks"]
    assert not at.exception


def test_grocery_copy_text_lists_items_by_aisle() -> None:
    at = _run("grocery")
    code = [c.value for c in at.code]
    assert code and code[0].startswith("Shopping list")
    assert code[0].index("Fruit & veg") < code[0].index("Dairy")
    assert "- Milk (2)" in code[0] and "- Apples" in code[0]


def test_meals_repeat_last_week_copies_once_then_disappears() -> None:
    at = _run("meals")
    repo = at.session_state["repo"]
    before = len(repo.meals)
    at.button(key="m_copy_last").click().run()
    assert len(repo.meals) == before + 1
    copied = [m for m in repo.meals.values() if m.day != TODAY - timedelta(days=7)]
    assert any(m.title == "Pasta" for m in copied)
    assert not [b for b in at.button if b.key == "m_copy_last"]  # nothing left to copy
    assert not at.exception
