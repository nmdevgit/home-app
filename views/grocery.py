"""Grocery: add at the top, aisle drop-downs with A-Z rows (edit on the row), a trolley view."""
from __future__ import annotations

import re

import streamlit as st

from core import rules
from core.errors import RepositoryError
from core.quickadd import parse_quick_grocery
from core.repo import GroceryItem, Repository
from ui import state, theme
from ui.common import (
    confirm_delete,
    friendly,
    gkey,
    load,
    run,
    set_undo,
    show_flash,
    version,
)
from ui.grouping import CATEGORY_ORDER
from ui.money import format_cents, parse_cents

LIMIT = 300
VIEW_KEY = "g_view"
EDIT_KEY = "g_edit"  # id of the row whose editor is open
OPEN_KEY = "g_open"  # aisles the user has expanded
CATS: tuple[tuple[str, str, str], ...] = (
    ("all", "All", ":material/apps:"),
    ("produce", "Fruit & veg", ":material/nutrition:"),
    ("dairy", "Dairy", ":material/egg:"),
    ("meat", "Meat", ":material/set_meal:"),
    ("bakery", "Bakery", ":material/bakery_dining:"),
    ("pantry", "Pantry", ":material/kitchen:"),
    ("frozen", "Frozen", ":material/ac_unit:"),
    ("drinks", "Drinks", ":material/local_cafe:"),
    ("household", "Household", ":material/cleaning_services:"),
    ("other", "Other", ":material/category:"),
)
_CAT_LABEL = {key: f"{icon} {label}" for key, label, icon in CATS}
_CAT_NAME = {key: label for key, label, _ in CATS}
_COUNT = re.compile(r"^\d{1,2}$")
AUTO_AISLE = "auto"


# ---- pure helpers -------------------------------------------------------------------------
def cart_stats(items: list[GroceryItem]) -> tuple[int, int, int]:
    """(in-cart count, total cents of priced in-cart items, in-cart items without a price)."""
    cart = [i for i in items if i.checked]
    missing = sum(i.price_cents is None for i in cart)
    return len(cart), rules.cart_total_cents(items), missing


def qty_of(item: GroceryItem) -> int | None:
    """Quantity as a stepper count: '' -> 1, '3' -> 3, anything else ('500g') -> None."""
    text = item.quantity.strip()
    if not text:
        return 1
    return int(text) if _COUNT.match(text) and int(text) > 0 else None


def split_items(text: str) -> list[str]:
    """'milk, bread\neggs' -> ['milk', 'bread', 'eggs'] (blank pieces dropped, max 30)."""
    return [p.strip() for p in re.split(r"[,\n;]+", text) if p.strip()][:30]


def list_as_text(items: list[GroceryItem]) -> str:
    """Plain-text shopping list for pasting into a message: unchecked items, grouped by aisle.

    Items already in the trolley are left out (they are picked). '' when nothing is left.
    """
    todo = [i for i in items if not i.checked]
    if not todo:
        return ""
    lines = ["Shopping list"]
    for cat in CATEGORY_ORDER:
        group = [i for i in todo if i.category == cat]
        if not group:
            continue
        lines += ["", _CAT_NAME.get(cat, cat.title())]
        lines += [f"- {i.name}" + (f" ({i.quantity.strip()})" if i.quantity.strip() else "")
                  for i in group]
    return "\n".join(lines)


def aisle_picker(key: str) -> None:
    """'Aisle' dropdown for new items; Auto keeps the guess made from each item's name."""
    st.selectbox("Aisle", (AUTO_AISLE, *CATEGORY_ORDER), key=key,
                 format_func=lambda c: _CAT_NAME.get(c, "Auto (guess from name)"))


def chosen_aisle(key: str, guessed: str) -> str:
    """The aisle picked in aisle_picker(key), or the guess when it was left on Auto."""
    picked = st.session_state.get(key, AUTO_AISLE)
    return guessed if picked == AUTO_AISLE else picked


# ---- callbacks (each mutates the repo; the next run re-queries) -------------------------------
def _add_many(repo: Repository, key: str) -> None:
    pieces = split_items(str(st.session_state.get(key, "")))
    if not pieces:
        return
    added = 0
    for piece in pieces:
        parsed = parse_quick_grocery(piece)
        category = chosen_aisle(f"{key}_aisle", parsed.category)
        if run(repo.add_grocery, parsed.name, parsed.quantity, category):
            added += 1
    if added:
        st.session_state["_flash"] = [("ok", f"Added {added} item{'s' if added != 1 else ''}.")]


def _add_one(repo: Repository, text: str, aisle_key: str) -> None:
    parsed = parse_quick_grocery(text)
    run(repo.add_grocery, parsed.name, parsed.quantity,
        chosen_aisle(aisle_key, parsed.category), ok=f"Added {parsed.name}.")


def _to_trolley(repo: Repository, item_id: str) -> None:
    run(repo.set_grocery_checked, item_id, True)


def _out_of_trolley(repo: Repository, item_id: str) -> None:
    run(repo.set_grocery_checked, item_id, False)


def _step(repo: Repository, item: GroceryItem, delta: int) -> None:
    n = (qty_of(item) or 1) + delta
    if n < 1:
        run(repo.set_grocery_checked, item.id, False)
        return
    run(repo.update_grocery, item.id, quantity=str(n))


def _readd(repo: Repository, key: str) -> None:
    """Frequently-bought pill: put it on the list and straight into the trolley."""
    picked = st.session_state.get(key)
    if not picked:
        return
    cats = st.session_state.get("g_freq_cats", {})
    try:
        item = repo.add_grocery(picked, "", cats.get(picked, "other"))
        repo.set_grocery_checked(item.id, True)
    except RepositoryError as exc:
        st.session_state["_flash"] = [("error", friendly(exc))]
    else:
        st.session_state["_flash"] = [("ok", f"{picked} added to the trolley.")]
    st.session_state[key] = None


def _set_price(repo: Repository, item_id: str, key: str) -> None:
    text = str(st.session_state.get(key, "")).strip()
    try:
        cents = parse_cents(text) if text else None
    except ValueError as exc:
        st.session_state["_flash"] = [("error", str(exc))]
        return
    run(repo.set_grocery_price, item_id, cents)


def _show_trolley() -> None:
    st.session_state[VIEW_KEY] = "Trolley"


def _show_shop() -> None:
    st.session_state[VIEW_KEY] = "Shop"


def _archive_checked(repo: Repository) -> None:
    try:
        ids = [i.id for i in repo.list_grocery(limit=LIMIT) if i.checked]
    except RepositoryError:
        ids = []
    if run(repo.archive_checked_grocery, ok="Done shopping. Trolley archived (you can undo)."):
        set_undo("grocery", ids, f"{len(ids)} grocery item(s)")


def _clear_trolley(repo: Repository) -> None:
    try:
        for item in repo.list_grocery(limit=LIMIT):
            if item.checked:
                repo.set_grocery_checked(item.id, False)
    except RepositoryError as exc:
        st.session_state["_flash"] = [("error", friendly(exc))]
        return
    st.session_state["_flash"] = [("ok", "Everything is back on the list.")]


def _save(repo: Repository, item_id: str, key: str) -> None:
    get = st.session_state.get
    if run(repo.update_grocery, item_id, name=get(f"{key}_n", ""),
           quantity=get(f"{key}_q", ""), category=get(f"{key}_c", "other"), ok="Item saved."):
        st.session_state.pop(EDIT_KEY, None)  # stays open on failure so nothing typed is lost


def _toggle_aisle(cat: str) -> None:
    st.session_state[OPEN_KEY] = st.session_state.get(OPEN_KEY, set()) ^ {cat}


def _toggle_edit(item_id: str) -> None:
    if st.session_state.get(EDIT_KEY) == item_id:
        st.session_state.pop(EDIT_KEY)
    else:
        st.session_state[EDIT_KEY] = item_id


# ---- shop (list) view -------------------------------------------------------------------------
def _stepper(repo: Repository, item: GroceryItem) -> None:
    qty = qty_of(item)
    minus, mid, plus = st.columns([1, 1, 1], vertical_alignment="center", gap="small")
    minus.button("", icon=":material/remove:", key=f"gp_m_{item.id}", on_click=_step,
                 args=(repo, item, -1), width="stretch", help="One less")
    mid.markdown(f"<div class='hh-qty'>{qty}</div>", unsafe_allow_html=True)
    plus.button("", icon=":material/add:", key=f"gp_p_{item.id}", on_click=_step,
                args=(repo, item, 1), width="stretch", help="One more")


def _row(repo: Repository, item: GroceryItem) -> None:
    """One line: tick (into / out of the trolley), name, edit button; editor opens underneath."""
    suffix = "__in" if item.checked else ""
    with st.container(key=f"grow_{item.id}{suffix}"):
        with st.container(horizontal=True, vertical_alignment="center", key=f"gline_{item.id}"):
            if item.checked:
                st.button("", icon=":material/check_circle:", key=f"gp_x_{item.id}",
                          on_click=_out_of_trolley, args=(repo, item.id),
                          help=f"Take {item.name} out of the trolley")
            else:
                st.button("", icon=":material/radio_button_unchecked:", key=f"gp_a_{item.id}",
                          on_click=_to_trolley, args=(repo, item.id),
                          help=f"Put {item.name} in the trolley")
            detail = [item.quantity.strip()] if item.quantity.strip() else []
            if item.price_cents is not None:
                detail.append(format_cents(item.price_cents))
            tail = f" :gray[· {' · '.join(detail)}]" if detail else ""
            st.markdown(f"**{item.name}**{tail}", width="stretch")
            st.button("", icon=":material/more_vert:", key=f"gp_e_{item.id}",
                      on_click=_toggle_edit, args=(item.id,), help=f"Edit {item.name}")
            confirm_delete(f"gro_{item.id}", repo.delete_grocery, item.id, what=item.name,
                           ok="Item deleted.", label="", block=False, help=f"Delete {item.name}")
        if st.session_state.get(EDIT_KEY) == item.id:
            _edit(repo, item)


def _list(repo: Repository, shown: list[GroceryItem], expand_all: bool) -> None:
    """One drop-down per aisle that has items, A-Z inside; ticking an item never moves it.

    Buttons with our own open set rather than st.expander: an expander is rebuilt (and snaps
    shut) when the count in its label changes. Closed aisles render no rows at all.
    """
    opened = st.session_state.get(OPEN_KEY, set())
    with st.container(key="g_list"):
        for cat in CATEGORY_ORDER:
            group = sorted((i for i in shown if i.category == cat),
                           key=lambda i: (i.name.casefold(), i.created_at))
            if not group:
                continue
            is_open = expand_all or cat in opened
            in_cart = sum(i.checked for i in group)
            tail = f" · {in_cart} in trolley" if in_cart else ""
            st.button(f"{_CAT_LABEL[cat]} ({len(group)}){tail}", key=f"gaisle_{cat}",
                      icon=":material/expand_less:" if is_open else ":material/expand_more:",
                      icon_position="right", on_click=_toggle_aisle, args=(cat,),
                      width="stretch", disabled=expand_all)
            if is_open:
                for item in group:
                    _row(repo, item)


def _add_form(repo: Repository) -> None:
    form_key = gkey("g", "g_names")
    with st.container(key="card_g_add"), st.form(f"form_{form_key}", border=False,
                                                 clear_on_submit=True):
        st.text_input("Add item", key=form_key, placeholder="e.g. milk, 2 bread")
        aisle_picker(f"{form_key}_aisle")
        st.form_submit_button("Add to list", type="primary", icon=":material/add:",
                              width="stretch", on_click=_add_many, args=(repo, form_key))


def _frequent(repo: Repository) -> None:
    try:
        freq = repo.frequent_grocery(limit=8)
    except RepositoryError as exc:
        st.error(friendly(exc))
        return
    if not freq:
        return
    st.session_state["g_freq_cats"] = {name: cat for name, cat in freq}
    with st.expander("Frequently bought", icon=":material/history:"), \
            st.container(key="g_freqrow"):
        st.pills("Frequently bought", [name for name, _ in freq], key="g_freq",
                 selection_mode="single", label_visibility="collapsed",
                 on_change=_readd, args=(repo, "g_freq"))


def _edit(repo: Repository, item: GroceryItem) -> None:
    key = f"ge_{item.id}_{version(item.name, item.quantity, item.category)}"
    st.text_input("Name", value=item.name, key=f"{key}_n")
    st.text_input("Quantity", value=item.quantity, key=f"{key}_q")
    st.selectbox("Aisle", CATEGORY_ORDER, index=CATEGORY_ORDER.index(item.category),
                 format_func=_CAT_NAME.get, key=f"{key}_c")
    st.button("Save", key=f"{key}_s", type="primary", on_click=_save,
              args=(repo, item.id, key), width="stretch")


def _cart_bar(items: list[GroceryItem]) -> None:
    count, total, missing = cart_stats(items)
    if not count:
        return
    # second line (hard break) keeps the total readable on a narrow phone bar
    extra = f"  \n{missing} without price" if missing else ""
    plural = "item" if count == 1 else "items"
    with st.container(key="cartbar"):
        left, right = st.columns([3, 2], vertical_alignment="center", gap="small")
        left.markdown(f"**{count} {plural}** · {format_cents(total)}{extra}")
        right.button("Trolley", icon=":material/shopping_cart:", key="g_open_trolley",
                     type="primary", on_click=_show_trolley, width="stretch")


def _shop(repo: Repository, items: list[GroceryItem]) -> None:
    _add_form(repo)
    query = st.text_input("Search the list", key="g_q", placeholder="Search your list",
                          icon=":material/search:", label_visibility="collapsed")
    needle = query.strip().lower()
    shown = [i for i in items if needle in i.name.lower()]
    if shown:
        _list(repo, shown, expand_all=bool(needle))  # a search shows its matches straight away
    elif needle:
        theme.empty("Not on your list", f"Add '{query.strip()[:40]}' below.")
        aisle_key = f"g_aisle_{needle}"  # per search, so a pick never carries over
        aisle_picker(aisle_key)
        st.button(f"Add {query.strip()[:40]}", icon=":material/add:", type="primary",
                  key="g_add_query", on_click=_add_one, args=(repo, query.strip(), aisle_key),
                  width="stretch")
    else:
        theme.empty("Nothing here yet", "Add an item above, or pick from Frequently bought.")
    _frequent(repo)
    text = list_as_text(items)
    if text:
        with st.expander("Copy list as text", icon=":material/content_copy:"):
            st.caption("Tap the copy icon in the corner, then paste it into a message.")
            st.code(text, language=None)
    _cart_bar(items)
    st.markdown('<div class="hh-cart-spacer">&nbsp;</div>', unsafe_allow_html=True)


# ---- trolley view -----------------------------------------------------------------------------
def _trolley_row(repo: Repository, item: GroceryItem) -> None:
    with st.container(key=f"trow_{item.id}"):
        top, rm = st.columns([5, 1], vertical_alignment="center", gap="small")
        label = f"**{item.name}**" + (f"  \n{item.quantity}" if qty_of(item) is None else "")
        top.markdown(label)
        rm.button("", icon=":material/close:", key=f"gt_rm_{item.id}", help="Remove from trolley",
                  on_click=_out_of_trolley, args=(repo, item.id), width="stretch")
        step, price = st.columns([3, 2], vertical_alignment="center", gap="small")
        with step:
            if qty_of(item) is not None:
                _stepper(repo, item)
        pkey = f"g_price_{item.id}_{item.price_cents}"
        start = "" if item.price_cents is None else f"{item.price_cents / 100:.2f}"
        price.text_input("Price", value=start, key=pkey, placeholder="$ price",
                         label_visibility="collapsed", on_change=_set_price,
                         args=(repo, item.id, pkey))


def _trolley(repo: Repository, items: list[GroceryItem]) -> None:
    cart = [i for i in items if i.checked]
    count, total, missing = cart_stats(items)
    st.button("Keep shopping", icon=":material/arrow_back:", key="g_back", on_click=_show_shop)
    if not cart:
        theme.empty("Your trolley is empty", "Tap + on an item in Shop to add it.")
        return
    plural = "item" if count == 1 else "items"
    extra = f", {missing} without price" if missing else ""
    with st.container(key="card_trolley_total"):
        st.markdown(f"**{count} {plural}**{extra}")
        theme.html_block(f'<div class="hh-total">{theme.esc(format_cents(total))}</div>')
    for item in cart:
        _trolley_row(repo, item)
    st.button("Done shopping", icon=":material/check_circle:", type="primary", key="g_done",
              on_click=_archive_checked, args=(repo,), width="stretch",
              help="Archives everything in the trolley (undo is offered).")
    st.button("Put everything back", icon=":material/undo:", key="g_clear",
              on_click=_clear_trolley, args=(repo,), width="stretch")
    confirm_delete("gro_checked", repo.delete_checked_grocery,
                   what=f"all {count} trolley items", ok="Deleted trolley items.",
                   label="Delete trolley items")
    st.markdown('<div class="hh-cart-spacer">&nbsp;</div>', unsafe_allow_html=True)


def render() -> None:
    repo = state.current_repo()
    if repo is None:
        return
    st.title("Grocery")
    show_flash()
    items: list[GroceryItem] = load(lambda: repo.list_grocery(limit=LIMIT))
    count = sum(i.checked for i in items)
    st.segmented_control(
        "View", ["Shop", "Trolley"], default="Shop", key=VIEW_KEY, width="stretch",
        label_visibility="collapsed",
        format_func=lambda v: v if v == "Shop" else f":material/shopping_cart: Trolley ({count})")
    if st.session_state.get(VIEW_KEY) == "Trolley":
        _trolley(repo, items)
    else:
        _shop(repo, items)
