"""The compact grocery list: A-Z within an aisle, edit and delete on the row, add at the top."""
from __future__ import annotations

from streamlit.testing.v1 import AppTest

from tests.test_ui_planner import _repo, _run


def _id(at: AppTest, name: str) -> str:
    return next(g.id for g in _repo(at).grocery.values() if g.name == name)


def _names_in_order(at: AppTest) -> list[str]:
    ids = {g.id: g.name for g in _repo(at).grocery.values()}
    return [ids[b.key[5:]] for b in at.button if b.key and b.key.startswith("gp_e_")]


def _add(at: AppTest, text: str, aisle: str) -> None:
    at.selectbox(key=next(s.key for s in at.selectbox if s.key.endswith("_aisle"))).set_value(aisle)
    at.text_input(key=next(t.key for t in at.text_input if t.key.startswith("g_names_"))
                  ).set_value(text)
    next(b for b in at.button if b.label == "Add to list").click().run()


def test_items_are_alphabetical_within_an_aisle_and_ticking_keeps_order() -> None:
    at = _run("grocery")
    _add(at, "zucchini, Apple, mango", "produce")
    expected = ["Apple", "mango", "zucchini", "Milk", "Bread"]
    assert _names_in_order(at) == expected
    at.button(key=f"gp_a_{_id(at, 'Apple')}").click().run()
    assert _names_in_order(at) == expected
    assert at.button(key=f"gp_x_{_id(at, 'Apple')}")


def test_edit_from_the_row_and_delete_without_opening_the_editor() -> None:
    at = _run("grocery")
    milk = _id(at, "Milk")
    at.button(key=f"gp_e_{milk}").click().run()
    name = next(t for t in at.text_input if t.key.startswith(f"ge_{milk}") and t.key.endswith("_n"))
    name.set_value("Oat milk")
    next(b for b in at.button if b.label == "Save").click().run()
    assert _repo(at).grocery[milk].name == "Oat milk"
    assert not [b for b in at.button if b.label == "Save"]  # editor closes after saving
    at.button(key=f"del_gro_{milk}_yes").click().run()
    assert milk not in _repo(at).grocery
    assert not at.exception


def test_aisles_start_closed_open_on_tap_and_close_again() -> None:
    at = _run("grocery")
    at.session_state["g_open"] = set()
    at.run()
    milk = _id(at, "Milk")
    assert _names_in_order(at) == []
    at.button(key="gaisle_dairy").click().run()
    assert _names_in_order(at) == ["Milk"]  # only the tapped aisle
    at.button(key=f"gp_a_{milk}").click().run()
    assert _names_in_order(at) == ["Milk"]  # stays open although its header text changed
    assert "1 in trolley" in at.button(key="gaisle_dairy").label
    at.button(key="gaisle_dairy").click().run()
    assert _names_in_order(at) == []


def test_search_shows_matches_without_opening_aisles() -> None:
    at = _run("grocery")
    at.session_state["g_open"] = set()
    at.run()
    at.text_input(key="g_q").set_value("bre").run()
    assert _names_in_order(at) == ["Bread"]
