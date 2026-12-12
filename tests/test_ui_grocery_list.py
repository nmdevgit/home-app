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


def test_edit_and_delete_from_the_row() -> None:
    at = _run("grocery")
    milk = _id(at, "Milk")
    assert not [b for b in at.button if b.key == f"del_gro_{milk}_yes"]
    at.button(key=f"gp_e_{milk}").click().run()
    name = next(t for t in at.text_input if t.key.startswith(f"ge_{milk}") and t.key.endswith("_n"))
    name.set_value("Oat milk")
    next(b for b in at.button if b.label == "Save").click().run()
    assert _repo(at).grocery[milk].name == "Oat milk"
    assert not [b for b in at.button if b.label == "Save"]  # editor closes after saving
    at.button(key=f"gp_e_{milk}").click().run()
    at.button(key=f"del_gro_{milk}_yes").click().run()
    assert milk not in _repo(at).grocery
    assert not at.exception
