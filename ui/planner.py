"""Planner widgets: week/day strip and progress ring."""
from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from ui import theme
from ui.grouping import week_start


def _pick(state_key: str, day: date) -> None:
    st.session_state[state_key] = day


def day_strip(name: str, today: date) -> date:
    """Seven day buttons (Mon-Sun) for the week of the selected day; tap one to select it.

    The selection lives in st.session_state[f"_day_{name}"]. Returns the selected day.
    """
    state_key = f"_day_{name}"
    selected = st.session_state.get(state_key)
    if not isinstance(selected, date):
        selected = today
        st.session_state[state_key] = selected
    start = week_start(selected)
    with st.container(key=f"weekstrip_{name}"):
        cols = st.columns(7, gap="small")
        for offset, col in enumerate(cols):
            day = start + timedelta(days=offset)
            label = f"{day:%a}  \n{day.day}"
            col.button(label, key=f"ds_{name}_{day.isoformat()}", width="stretch",
                       type="primary" if day == selected else "secondary",
                       on_click=_pick, args=(state_key, day),
                       help=f"{day:%A %d %B}" + (" (today)" if day == today else ""))
    return selected


def shift_selected(name: str, days: int) -> None:
    key = f"_day_{name}"
    cur = st.session_state.get(key)
    if isinstance(cur, date):
        st.session_state[key] = cur + timedelta(days=days)


def hero(greeting: str, date_text: str, done: int, total: int) -> None:
    line = f"{int(done)} of {int(total)} tasks done" if total else "Nothing due today"
    pct = int(100 * done / total) if total else 100
    theme.html_block(
        f'<div class="hh-hero2"><div class="hh-herotxt"><div class="hh-hi">{theme.esc(greeting)}'
        f'</div><div class="hh-date">{theme.esc(date_text)}</div>'
        f'<div class="hh-prog">{theme.esc(line)}</div></div>'
        f'<div class="hh-ringwrap"><div class="hh-ring" style="--p:{pct}" role="progressbar" '
        f'aria-label="{theme.esc(line)}" aria-valuemin="0" aria-valuemax="100" '
        f'aria-valuenow="{pct}"><b>{pct}%</b></div></div></div>'
    )
