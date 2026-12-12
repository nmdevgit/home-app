"""Round 5: inputs reset and lists refresh after every mutation (stale-form regression tests),
the trolley flow, the quick-add sheet and the 5-item navigation."""
from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from tests.ui_fake import FakeRepo
from ui import nav
from ui.grouping import CATEGORY_ORDER


def _script() -> None:
    from datetime import date

    import streamlit as st

    from tests.ui_fake import FakeRepo
    from ui import quick_dialog
    from views import events, expenses, grocery, meals, notes, tasks

    if "repo" not in st.session_state:
        repo = FakeRepo()
        repo.add_task("Vacuum", "nick", date.today())
        repo.add_grocery("Milk", "2", "dairy")
        repo.add_grocery("Bread", "", "bakery")
        st.session_state["repo"] = repo
        st.session_state["me"] = "nick"
    page = st.session_state["page"]
    if page == "quick":
        quick_dialog.quick_add(st.session_state["repo"], "nick")
        return
    {"events": events, "expenses": expenses, "grocery": grocery, "meals": meals,
     "notes": notes, "tasks": tasks}[page].render()


def _run(page: str) -> AppTest:
    at = AppTest.from_function(_script, default_timeout=20)
    at.session_state["page"] = page
    at.session_state["g_open"] = set(CATEGORY_ORDER)  # aisles start closed
    return at.run()


def _repo(at: AppTest) -> FakeRepo:
    return at.session_state["repo"]


def test_nav_has_exactly_five_items() -> None:
    assert nav.TABS == ("today", "tasks", "grocery", "calendar", "more")
    assert nav.APP_VERSION == "r9-aisle-dropdowns"
    for gone in ("agenda", "bills", "templates", "goals"):
        assert gone not in nav.url_paths()


def test_task_form_resets_after_add() -> None:
    at = _run("tasks")
    at.text_input(key="ta_0_title").set_value("Wash car")
    at.button(key="ta_0_submit").click().run()
    assert any(t.title == "Wash car" for t in _repo(at).tasks.values())
    assert at.text_input(key="ta_1_title").value == ""  # brand-new empty widget
    assert not [t for t in at.text_input if t.key == "ta_0_title"]
    assert any("Wash car" in c.label for c in at.checkbox)  # list re-queried


def test_notes_and_meals_and_expenses_forms_reset() -> None:
    at = _run("notes")
    at.text_input(key="n_title_0").set_value("Wifi")
    at.button(key="n_add_0").click().run()
    assert at.text_input(key="n_title_1").value == ""
    assert any("Wifi" in e.label for e in at.expander)
    at = _run("expenses")
    at.text_input(key="x_desc_0").set_value("Lunch")
    at.text_input(key="x_amt_0").set_value("12.50")
    at.button(key="x_add_0").click().run()
    assert at.text_input(key="x_desc_1").value == "" and at.text_input(key="x_amt_1").value == ""
    at = _run("meals")
    at.text_input(key="m_title_0").set_value("Soup")
    at.button(key="m_add_0").click().run()
    assert at.text_input(key="m_title_1").value == ""


def test_calendar_form_resets_and_event_listed() -> None:
    at = _run("events")
    at.text_input(key="ev_title_0").set_value("Dinner")
    at.button(key="ev_add_0").click().run()
    assert at.text_input(key="ev_title_1").value == ""
    assert any("Dinner" in m.value for m in at.markdown)


def test_complete_then_undo_checkbox_is_fresh() -> None:
    at = _run("tasks")
    task = next(iter(_repo(at).tasks.values()))
    at.checkbox(key=f"tasks_chk_{task.id}_open").check().run()
    at.button(key="undo_btn").click().run()
    box = at.checkbox(key=f"tasks_chk_{task.id}_open")
    assert box.value is False  # not the stale "checked" the user last clicked


def test_grocery_multi_add_clears_and_lists() -> None:
    at = _run("grocery")
    at.text_input(key="g_names_0").set_value("eggs, 2 apples\nbutter")
    next(b for b in at.button if b.label == "Add to list").click().run()
    names = sorted(g.name.lower() for g in _repo(at).grocery.values())
    assert {"eggs", "apples", "butter"} <= set(names)
    ids = {g.name.lower(): g.id for g in _repo(at).grocery.values()}
    assert at.button(key=f"gp_a_{ids['eggs']}")  # shows up as a row straight away


def test_trolley_flow_total_price_and_delete_refresh() -> None:
    at = _run("grocery")
    repo = _repo(at)
    milk = next(g for g in repo.grocery.values() if g.name == "Milk")
    at.button(key=f"gp_a_{milk.id}").click().run()
    assert repo.grocery[milk.id].checked
    at.button(key="g_open_trolley").click().run()
    at.button(key=f"gp_p_{milk.id}").click().run()
    assert repo.grocery[milk.id].quantity == "3"
    assert any("1 item" in m.value and "1 without price" in m.value for m in at.markdown)
    at.text_input(key=f"g_price_{milk.id}_None").set_value("$3.50").run()
    assert repo.grocery[milk.id].price_cents == 350
    assert any("$3.50" in m.value for m in at.markdown)
    at.button(key=f"gt_rm_{milk.id}").click().run()
    assert not repo.grocery[milk.id].checked
    assert any("trolley is empty" in m.value for m in at.markdown)
    # delete refreshes the list immediately
    at.button(key="g_back").click().run()
    at.button(key=f"gp_a_{milk.id}").click().run()
    at.button(key="g_open_trolley").click().run()
    at.button(key="del_gro_checked_yes").click().run()
    assert milk.id not in repo.grocery
    assert not [b for b in at.button if b.key == f"gp_a_{milk.id}"]


def test_quick_add_task_clears_and_closes() -> None:
    at = _run("quick")
    at.text_input(key="qa_t_title_0").set_value("Buy stamps")
    at.button(key="qa_go_0").click().run()
    repo = _repo(at)
    assert any(t.title == "Buy stamps" for t in repo.tasks.values())
    assert not at.exception


def test_quick_add_another_keeps_open_with_cleared_fields() -> None:
    at = _run("quick")
    at.text_input(key="qa_t_title_0").set_value("One")
    at.button(key="qa_more_0").click().run()
    assert at.text_input(key="qa_t_title_1").value == ""
    assert any(t.title == "One" for t in _repo(at).tasks.values())


def test_quick_add_friendly_chips_and_parser_bonus() -> None:
    at = _run("quick")
    at.text_input(key="qa_t_title_0").set_value("Bins friday for natalie !high")
    at.run()
    at.button(key="qa_go_0").click().run()
    added = [t for t in _repo(at).tasks.values() if t.title == "Bins"]
    assert added and added[0].assignee == "natalie" and added[0].priority == "high"
    assert added[0].due_date is not None


def test_quick_add_grocery_several_items() -> None:
    at = _run("quick")
    at.segmented_control(key="qa_kind").set_value("Grocery").run()
    at.text_area(key="qa_g_items_0").set_value("tea, 2 milk\nrice")
    at.button(key="qa_go_0").click().run()
    names = {g.name.lower() for g in _repo(at).grocery.values()}
    assert {"tea", "milk", "rice"} <= names


@pytest.mark.parametrize("kind", ["Event", "Expense"])
def test_quick_add_event_and_expense(kind: str) -> None:
    at = _run("quick")
    at.segmented_control(key="qa_kind").set_value(kind).run()
    if kind == "Event":
        at.text_input(key="qa_e_title_0").set_value("Party")
    else:
        at.text_input(key="qa_x_desc_0").set_value("Pizza")
        at.text_input(key="qa_x_amt_0").set_value("20")
    at.button(key="qa_go_0").click().run()
    repo = _repo(at)
    assert (repo.events if kind == "Event" else repo.expenses)


def test_quick_add_failure_shows_the_specific_reason_in_the_sheet() -> None:
    from core.errors import ValidationError

    at = _run("quick")

    def refuse(*_a: object, **_k: object) -> None:
        raise ValidationError("Title is too long (max 200 characters).")

    _repo(at).add_task = refuse  # type: ignore[method-assign]
    at.text_input(key="qa_t_title_0").set_value("anything")
    at.button(key="qa_go_0").click().run()
    assert [e.value for e in at.error] == ["Title is too long (max 200 characters)."]
    leftover = at.session_state["_flash"] if "_flash" in at.session_state else []
    assert not leftover  # the reason was shown once, not left queued for later
    assert not at.exception


def test_quick_add_unexpected_errors_are_not_swallowed() -> None:
    at = _run("quick")
    _repo(at).add_task = lambda *_a, **_k: (_ for _ in ()).throw(  # type: ignore[method-assign]
        RuntimeError("boom"))
    at.text_input(key="qa_t_title_0").set_value("anything")
    at.button(key="qa_go_0").click().run()
    # a non-repository error is a bug, not a user mistake: it must not be swallowed silently
    assert at.exception
