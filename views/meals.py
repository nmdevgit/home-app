"""Meals page: Mon-Sun week view, add/edit/archive, ingredients to grocery."""
from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from core.repo import Meal, Repository
from ui import state, theme
from ui.common import (
    archive_item,
    bump,
    confirm_delete,
    flash,
    gkey,
    load,
    run,
    run_value,
    show_flash,
    today,
    version,
)
from ui.grouping import plan_meal_copy, week_start

SLOTS = ("breakfast", "lunch", "dinner")
LIMIT = 100


def _shift_week(days: int) -> None:
    st.session_state["m_week"] = st.session_state["m_week"] + timedelta(days=days)


def _this_week() -> None:
    st.session_state["m_week"] = week_start(today())


def _add(repo: Repository) -> None:
    get = st.session_state.get
    day = get(gkey("m", "m_day"))
    if not isinstance(day, date):
        st.session_state["_flash"] = [("error", "Pick a day.")]
        return
    if run(repo.add_meal, day, get(gkey("m", "m_title"), ""), get(gkey("m", "m_ing"), ""),
           get(gkey("m", "m_slot"), "dinner"), ok="Meal added."):
        bump("m")


def _save(repo: Repository, meal_id: str, key: str) -> None:
    get = st.session_state.get
    run(repo.update_meal, meal_id, title=get(f"{key}_t", ""),
        ingredients=get(f"{key}_i", ""), slot=get(f"{key}_s", "dinner"), ok="Meal saved.")


def _archive(repo: Repository, meal_id: str, title: str) -> None:
    archive_item("meal", repo.archive_meal, meal_id, title, "Meal archived.")


def _to_grocery(repo: Repository, meal_id: str) -> None:
    count = run_value(repo.meal_to_grocery, meal_id)
    if count is not None:
        st.toast(f"Added {count} ingredient(s) to the grocery list.")


def _meal(repo: Repository, meal: Meal) -> None:
    with st.container(key=f"card_meal_{meal.id}"):
        st.write(f"**{meal.title}**")
        theme.pills(theme.badge(meal.slot.title(), "accent"))
        _meal_details(repo, meal)


def _meal_details(repo: Repository, meal: Meal) -> None:
    with st.expander("Details and edit"):
        key = f"me_{meal.id}_" + version(meal.title, meal.slot, meal.ingredients)
        st.text_input("Title", value=meal.title, key=f"{key}_t")
        st.selectbox("Slot", SLOTS, index=SLOTS.index(meal.slot), format_func=str.title,
                     key=f"{key}_s")
        st.text_area("Ingredients (one per line)", value=meal.ingredients, key=f"{key}_i")
        st.button("Save", key=f"{key}_save", type="primary", on_click=_save,
                  args=(repo, meal.id, key), width="stretch")
        if meal.ingredients.strip():
            st.button("Add ingredients to grocery", key=f"{key}_g", on_click=_to_grocery,
                      args=(repo, meal.id), width="stretch")
        with st.popover("Archive", width="stretch"):
            st.write("Archive this meal? It is hidden, and you can restore it any time.")
            st.button("Yes, archive", key=f"{key}_a", on_click=_archive,
                      args=(repo, meal.id, meal.title), width="stretch")
        confirm_delete(f"meal_{meal.id}", repo.delete_meal, meal.id, what="this meal",
                       ok="Meal deleted.")


def _do_copy(repo: Repository, plan: list[tuple[date, str, str, str]]) -> None:
    added = sum(1 for day, title, ingredients, slot in plan
                if run(repo.add_meal, day, title, ingredients, slot))
    if added:
        flash(f"Copied {added} meal{'s' if added != 1 else ''} from last week.", "ok")


def _copy_last_week(repo: Repository, week: date, meals: list[Meal]) -> None:
    """Repeat last week's plan into this one; meals already planned are left alone."""
    previous: list[Meal] = load(lambda: repo.list_meals(week - timedelta(days=7),
                                                      week - timedelta(days=1), limit=LIMIT))
    plan = plan_meal_copy(previous, meals)
    if not plan:
        return
    with st.popover(f"Repeat last week ({len(plan)})", icon=":material/content_copy:",
                    width="stretch"):
        st.markdown(f"**Copy {len(plan)} meal{'s' if len(plan) != 1 else ''} from last week?**  \n"
                    "Anything already planned this week is kept.")
        st.button("Yes, copy them", key="m_copy_last", type="primary", width="stretch",
                  on_click=_do_copy, args=(repo, plan))


def _add_form(week: date) -> None:
    repo = state.current_repo()
    with st.expander("Add a meal"):
        now = today()
        default = now if week <= now <= week + timedelta(days=6) else week
        st.date_input("Day", value=default, format="YYYY-MM-DD", key=gkey("m", "m_day"))
        st.selectbox("Meal", SLOTS, index=2, format_func=str.title, key=gkey("m", "m_slot"))
        st.text_input("Title", key=gkey("m", "m_title"))
        st.text_area("Ingredients (one per line)", key=gkey("m", "m_ing"))
        st.button("Add meal", type="primary", width="stretch", on_click=_add,
                  args=(repo,), key=gkey("m", "m_add"))


def render() -> None:
    repo = state.current_repo()
    if repo is None:
        return
    st.title("Meals")
    show_flash()
    st.session_state.setdefault("m_week", week_start(today()))
    week: date = st.session_state["m_week"]
    with st.container(key="navrow_meals"):
        prev_col, mid_col, next_col = st.columns(3)
        prev_col.button("", icon=":material/chevron_left:", on_click=_shift_week, args=(-7,),
                        width="stretch", help="Previous week")
        mid_col.button("This week", on_click=_this_week, width="stretch")
        next_col.button("", icon=":material/chevron_right:", on_click=_shift_week, args=(7,),
                        width="stretch", help="Next week")
    end = week + timedelta(days=6)
    st.caption(theme.week_label(week))
    _add_form(week)
    meals: list[Meal] = load(lambda: repo.list_meals(week, end, limit=LIMIT))
    _copy_last_week(repo, week, meals)
    slot_rank = {s: n for n, s in enumerate(SLOTS)}
    for offset in range(7):
        day = week + timedelta(days=offset)
        theme.section(f"{day:%A %d %b}", tone="today" if day == today() else "")
        todays = sorted((m for m in meals if m.day == day), key=lambda m: slot_rank[m.slot])
        if not todays:
            st.caption("Nothing planned.")
        for meal in todays:
            _meal(repo, meal)
