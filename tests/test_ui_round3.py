"""AppTest smoke + flow tests for the round-3 pages (fake repo and real SqliteRepository)."""
from __future__ import annotations

import io
import zipfile
from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

from core.repo import EXPORT_TABLES
from tests.ui_fake import FakeRepo
from ui import theme
from ui.export import build_export_zip, rows_to_csv

PAGES = ["activity", "events", "search", "archive", "dashboard",
         "expenses", "grocery", "meals", "more", "notes", "settings", "stats", "tasks"]


def _script() -> None:
    from datetime import date

    import streamlit as st

    from core.sqlite_repo import SqliteRepository
    from tests.ui_fake import FakeRepo
    from views import (
        activity,
        archive,
        dashboard,
        events,
        expenses,
        grocery,
        meals,
        more,
        notes,
        search,
        settings,
        stats,
        tasks,
    )

    if "repo" not in st.session_state:
        repo = FakeRepo() if st.session_state["backend"] == "fake" else SqliteRepository(
            ":memory:", "nick")
        today = date.today()
        task = repo.add_task("Vacuum", "nick", today, "weekly", "lounge", "high", True)
        repo.add_task("Late one", "natalie", date(2020, 1, 1))
        repo.add_subtask(task.id, "Lounge")
        repo.complete_task(repo.add_task("Done one", "nick").id)
        repo.add_grocery("Milk", "2", "dairy")
        repo.add_meal(today, "Pasta", "pasta\nsauce")
        repo.add_note("Wifi", "pw", True)
        repo.add_expense(today, "Dinner", 5000, "nick")
        repo.add_event("Anniversary", today, "both")
        st.session_state["repo"] = repo
        st.session_state["me"] = "nick"
    pages = {"archive": archive, "dashboard": dashboard,
             "expenses": expenses, "grocery": grocery, "meals": meals,
             "more": more, "search": search, "events": events,
             "activity": activity, "notes": notes,
             "settings": settings, "stats": stats, "tasks": tasks}
    pages[st.session_state["page"]].render()


def _run(page: str, backend: str = "fake") -> AppTest:
    at = AppTest.from_function(_script, default_timeout=20)
    at.session_state["page"] = page
    at.session_state["backend"] = backend
    at.session_state["g_open"] = {"dairy"}  # aisles start closed
    return at.run()


@pytest.mark.parametrize("backend", ["fake", "sqlite"])
@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page: str, backend: str) -> None:
    at = _run(page, backend)
    assert not at.exception
    assert not at.error


def test_task_groups_and_subtask_progress() -> None:
    at = _run("tasks")
    headings = " ".join(m.value for m in at.markdown)
    assert "Overdue" in headings and "Later" in headings
    assert "0/1 steps" in headings


def test_expenses_balance_and_settle() -> None:
    at = _run("expenses")
    assert any("Natalie owes Nick" in m.value for m in at.markdown)
    at.button(key="x_settle").click().run()
    assert not at.exception
    kinds = [e.kind for e in at.session_state["repo"].expenses.values()]
    assert "settlement" in kinds
    assert any("All square" in m.value for m in at.markdown)


def test_expense_rejects_bad_amount() -> None:
    at = _run("expenses")
    at.text_input(key="x_desc_0").set_value("Lunch")
    at.text_input(key="x_amt_0").set_value("abc")
    at.button(key="x_add_0").click().run()
    assert any("amount" in e.value.lower() for e in at.error)


def test_settings_download_prepared() -> None:
    at = _run("settings")
    at.button(key="export_prepare").click().run()
    assert not at.exception
    assert zipfile.is_zipfile(io.BytesIO(at.session_state["export_zip"]))


def test_export_zip_has_all_tables_and_neutralises_formulas() -> None:
    repo = FakeRepo()
    with zipfile.ZipFile(io.BytesIO(build_export_zip(repo))) as zf:
        names = set(zf.namelist())
        notes = zf.read("notes.csv").decode()
    assert "tasks.csv" in names and len(names) == len(EXPORT_TABLES)
    assert "'=SUM(A1)" in notes
    assert rows_to_csv([]).strip() == ""


def test_theme_escapes_html() -> None:
    assert "<script>" not in theme.badge("<script>alert(1)</script>")
    assert "&lt;b&gt;" in theme.badge("<b>")
    assert theme.due_badge(date(2026, 1, 1), date(2026, 1, 3)).count("Overdue 2d") == 1
    assert theme.person_badge("zzz").count("Either") == 1


def test_delete_note_forever() -> None:
    at = _run("notes")
    repo: FakeRepo = at.session_state["repo"]
    note_id = next(iter(repo.notes))
    at.button(key=f"del_note_{note_id}_yes").click().run()
    assert not at.exception and note_id not in repo.notes


def test_delete_task_removes_subtasks() -> None:
    at = _run("tasks")
    repo: FakeRepo = at.session_state["repo"]
    task = next(t for t in repo.tasks.values() if t.title == "Vacuum")
    assert any(s.task_id == task.id for s in repo.subtasks.values())
    at.button(key=f"del_task_{task.id}_yes").click().run()
    assert task.id not in repo.tasks and not repo.subtasks


def test_delete_checked_grocery_and_purge_archive() -> None:
    at = _run("grocery")
    repo: FakeRepo = at.session_state["repo"]
    item = next(iter(repo.grocery.values()))
    at.button(key=f"gp_a_{item.id}").click().run()
    at.session_state["g_view"] = "Trolley"
    at.run()
    at.button(key="del_gro_checked_yes").click().run()
    assert not repo.grocery
    task = next(iter(repo.tasks.values()))
    repo.archive_task(task.id)
    at = _run("archive")
    at.session_state["repo"] = repo
    at.run()
    at.button(key="del_purge_yes").click().run()
    assert not repo.archived_tasks and not at.exception


def test_search_page_finds_task() -> None:
    at = _run("search")
    at.text_input(key="s_q").set_value("vacuum").run()
    assert not at.exception
    assert any("Vacuum" in m.value for m in at.markdown)


def test_bulk_done_and_undo_bar() -> None:
    at = _run("tasks")
    repo: FakeRepo = at.session_state["repo"]
    at.toggle(key="t_select").set_value(True).run()
    task = next(t for t in repo.tasks.values() if t.title == "Vacuum")
    at.checkbox(key=f"sel_{task.id}").check().run()
    at.button(key="bk_arch").click().run()
    assert not at.exception and task.id not in repo.tasks


def test_complete_shows_undo_then_reopens() -> None:
    at = _run("tasks")
    repo: FakeRepo = at.session_state["repo"]
    task = next(t for t in repo.tasks.values() if t.title == "Late one")
    at.checkbox(key=f"tasks_chk_{task.id}_open").check().run()
    assert repo.tasks[task.id].status == "done"
    at.button(key="undo_btn").click().run()
    assert repo.tasks[task.id].status == "open" and not at.exception


def test_settings_look_saves_prefs() -> None:
    at = _run("settings")
    at.toggle(key="lk_compact").set_value(True).run()
    at.button(key="lk_save").click().run()
    repo: FakeRepo = at.session_state["repo"]
    assert not at.exception and repo.prefs.compact is True


def test_signed_out_nav_includes_new_paths() -> None:
    from ui import nav
    assert {"calendar", "search", "activity", "meals"} <= set(nav.url_paths())


def test_bulk_archive_then_undo_restores() -> None:
    at = _run("tasks")
    repo: FakeRepo = at.session_state["repo"]
    at.toggle(key="t_select").set_value(True).run()
    task = next(t for t in repo.tasks.values() if t.title == "Vacuum")
    at.checkbox(key=f"sel_{task.id}").check().run()
    at.button(key="bk_arch").click().run()
    at.button(key="undo_btn").click().run()
    assert task.id in repo.tasks and not at.exception


def test_tasks_page_archived_section_restores() -> None:
    at = _run("tasks")
    repo: FakeRepo = at.session_state["repo"]
    task = next(t for t in repo.tasks.values() if t.title == "Vacuum")
    repo.archive_task(task.id)
    at.run()
    assert any("Archived (1)" in e.label for e in at.expander)
    at.button(key=f"tr_{task.id}").click().run()
    assert task.id in repo.tasks and not at.exception


def test_archive_meal_undo_and_everything_else_tab() -> None:
    at = _run("meals")
    repo: FakeRepo = at.session_state["repo"]
    meal = next(iter(repo.meals.values()))
    repo.update_meal(meal.id, day=date(2025, 1, 1))  # conftest pins today to 2025-01-01
    at.run()
    arch_key = next(b.key for b in at.button
                    if b.key and b.key.startswith(f"me_{meal.id}_") and b.key.endswith("_a"))
    at.button(key=arch_key).click().run()
    assert meal.id not in repo.meals
    at.button(key="undo_btn").click().run()
    assert meal.id in repo.meals and not at.exception
    repo.archive_meal(meal.id)
    at.session_state["page"] = "archive"
    at.run()
    at.button(key=f"ro_meal_{meal.id}").click().run()
    assert meal.id in repo.meals and not at.exception


def test_archive_checked_grocery_undo() -> None:
    at = _run("grocery")
    repo: FakeRepo = at.session_state["repo"]
    milk = next(iter(repo.grocery.values()))
    at.button(key=f"gp_a_{milk.id}").click().run()
    at.session_state["g_view"] = "Trolley"
    at.run()
    at.button(key="g_done").click().run()
    assert milk.id not in repo.grocery
    at.button(key="undo_btn").click().run()
    assert milk.id in repo.grocery and not at.exception


def test_every_archived_kind_has_restore_and_delete() -> None:
    from typing import get_args

    from core.repo import ArchivedKind
    from views import archive
    repo = FakeRepo()
    for kind in get_args(ArchivedKind):
        assert callable(archive._delete_fn(repo, kind)), kind
        assert kind in archive._KINDS, kind
    assert callable(repo.restore_item)
