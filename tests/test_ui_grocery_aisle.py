"""Choosing the aisle when adding a grocery item; Auto keeps the guess from the name."""
from __future__ import annotations

from streamlit.testing.v1 import AppTest

from tests.test_ui_planner import _repo, _run


def _aisles(at: AppTest) -> dict[str, str]:
    return {g.name.lower(): g.category for g in _repo(at).grocery.values()}


def _add_on_page(at: AppTest, text: str) -> None:
    at.text_input(key="g_names_0").set_value(text)
    next(b for b in at.button if b.label == "Add to list").click().run()


def test_page_add_auto_guesses() -> None:
    at = _run("grocery")
    _add_on_page(at, "eggs, widget")
    assert _aisles(at)["eggs"] == "dairy"
    assert _aisles(at)["widget"] == "other"


def test_page_add_uses_chosen_aisle_for_every_item() -> None:
    at = _run("grocery")
    at.selectbox(key="g_names_0_aisle").set_value("frozen")
    _add_on_page(at, "eggs, widget")
    assert _aisles(at)["eggs"] == "frozen"
    assert _aisles(at)["widget"] == "frozen"
    assert not at.exception


def test_search_add_uses_chosen_aisle() -> None:
    at = _run("grocery")
    at.text_input(key="g_q").set_value("widget").run()
    at.selectbox(key="g_aisle_widget").set_value("household")
    at.button(key="g_add_query").click().run()
    assert _aisles(at)["widget"] == "household"


def test_quick_add_uses_chosen_aisle() -> None:
    at = _run("quick")
    at.segmented_control(key="qa_kind").set_value("Grocery").run()
    at.selectbox(key="qa_g_aisle_0").set_value("pantry")
    at.text_area(key="qa_g_items_0").set_value("milk")
    at.button(key="qa_go_0").click().run()
    added = [g.category for g in _repo(at).grocery.values() if g.name.lower() == "milk"]
    assert "pantry" in added
