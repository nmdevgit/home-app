"""Quick-add sheet behind the big "+" button: Task / Grocery / Event / Expense chips.

No syntax to learn: every option is a visible chip. The free-text parser still runs on the
task title and grocery lines as a bonus, and the sheet shows live what it understood.
After a successful add the widgets are rebuilt with fresh keys (ui.common.bump), so nothing
typed before is ever left behind.
"""
from __future__ import annotations

from datetime import date, timedelta

import streamlit as st
from streamlit.errors import StreamlitAPIException

from core.errors import RepositoryError
from core.quickadd import parse_quick_grocery, parse_quick_task
from core.repo import Repository
from ui import state, theme
from ui.common import FLASH_KEY, bump, flash, friendly, gkey, run, today
from ui.money import parse_cents

KINDS = ("Task", "Grocery", "Event", "Expense")
KIND_ICONS = {"Task": ":material/task_alt:", "Grocery": ":material/shopping_basket:",
              "Event": ":material/event:", "Expense": ":material/payments:"}
WHEN = ("Today", "Tomorrow", "Pick date")
WHO = {"either": "Both", "nick": "Nick", "natalie": "Natalie"}
PRI = {"high": "High", "normal": "Normal", "low": "Low"}
REPEAT = {"none": "No repeat", "daily": "Daily", "weekly": "Weekly", "monthly": "Monthly"}


def _k(base: str) -> str:
    return gkey("qa", f"qa_{base}")


def _chips(
    label: str, options: dict[str, str] | tuple[str, ...], base: str, default: str
) -> str:
    """Single-choice chips that always return a value (re-tapping keeps the default)."""
    labels = options if isinstance(options, dict) else {o: o for o in options}
    picked = st.segmented_control(label, list(labels), default=default, key=_k(base),
                                  format_func=labels.get, width="stretch")
    return picked or default


def _when(base: str, allow_none: bool) -> date | None:
    options = (("No date",) if allow_none else ()) + WHEN
    choice = _chips("When", options, base, "No date" if allow_none else "Today")
    now = today()
    if choice == "Today":
        return now
    if choice == "Tomorrow":
        return now + timedelta(days=1)
    if choice == "Pick date":
        picked = st.date_input("Date", value=now, format="YYYY-MM-DD", key=_k(base + "_d"))
        return picked if isinstance(picked, date) else now
    return None


def _finish(message: str, another: bool) -> None:
    """After a successful add: toast, then either stay open (cleared) or close the sheet."""
    bump("qa")
    if another:
        st.toast(message, icon=":material/check_circle:")
        try:
            st.rerun(scope="fragment")
        except StreamlitAPIException:  # not inside a fragment rerun (e.g. AppTest)
            st.rerun()
    flash(message, "ok")
    st.rerun()


def _fail(fallback: str) -> None:
    """Show why an add failed, inside the sheet.

    run() queues the repository's specific message (e.g. "title is too long") for the next page
    render, which would be behind this dialog. Take it from the queue and show it here instead;
    only fall back to the generic text when there is no specific reason.
    """
    queued = st.session_state.pop(FLASH_KEY, [])
    reasons = [message for kind, message in queued if kind == "error"]
    st.error(reasons[0] if reasons else fallback)


def _buttons(label: str) -> tuple[bool, bool]:
    done = st.button(label, type="primary", icon=":material/check:", key=_k("go"),
                     width="stretch")
    more = st.button("Add and add another", icon=":material/add:", key=_k("more"),
                     width="stretch")
    return done, more


def _task(repo: Repository, me: str) -> None:
    text = st.text_input("What needs doing?", key=_k("t_title"), placeholder="e.g. Vacuum lounge")
    when = _when("t_when", allow_none=True)
    who = _chips("Who", WHO, "t_who", "either")
    pri = _chips("Priority", PRI, "t_pri", "normal")
    rep = _chips("Repeat", REPEAT, "t_rep", "none")
    try:  # bonus: words like "friday", "for natalie", "!high" in the title are understood
        q = parse_quick_task(text, today()) if text.strip() else None
    except (RepositoryError, ValueError):
        q = None
    title = q.title if q else text.strip()
    due = when or (q.due_date if q else None)
    assignee = who if who != "either" or q is None else q.assignee
    priority = pri if pri != "normal" or q is None else q.priority
    repeat = rep if rep != "none" or q is None else q.recurrence
    if title:
        st.caption("This will be added as:")
        theme.pills(
            theme.badge(title[:40]),
            theme.person_badge(assignee),
            theme.due_badge(due, today()) if due else theme.badge("No date"),
            theme.priority_badge(priority),
            theme.badge(f"Repeats {repeat}") if repeat != "none" else "",
        )
    done, more = _buttons("Add task")
    if done or more:
        if not title:
            st.error("Type what needs doing first.")
            return
        if run(repo.add_task, title, assignee, due, repeat, "", priority, False):
            _finish(f"Task added: {title[:40]}", more)
        else:
            _fail("Could not add the task. Try again.")


def _grocery(repo: Repository) -> None:
    text = st.text_area("Items", key=_k("g_items"), height=110,
                        placeholder="milk, 2 bread, 500g mince\n(commas or new lines)")
    # local import: views import this module's siblings
    from views.grocery import aisle_picker, chosen_aisle, split_items

    aisle_picker(_k("g_aisle"))
    parsed = [parse_quick_grocery(p) for p in split_items(text)]
    aisles = [chosen_aisle(_k("g_aisle"), p.category) for p in parsed]
    if parsed:
        st.caption("This will be added as:")
        theme.pills(*(theme.badge(f"{p.quantity + ' ' if p.quantity else ''}{p.name[:24]} "
                                  f"· {a}") for p, a in zip(parsed[:10], aisles, strict=False)))
    done, more = _buttons("Add to list")
    if done or more:
        if not parsed:
            st.error("Type at least one item.")
            return
        ok = sum(1 for p, a in zip(parsed, aisles, strict=True)
                 if run(repo.add_grocery, p.name, p.quantity, a))
        if ok:
            _finish(f"Added {ok} item{'s' if ok != 1 else ''} to the list", more)
        else:
            _fail("Could not add those items.")


def _event(repo: Repository) -> None:
    title = st.text_input("Event", key=_k("e_title"), placeholder="e.g. Dinner with friends")
    day = _when("e_when", allow_none=False) or today()
    who = _chips("Who", {"both": "Both", "nick": "Nick", "natalie": "Natalie"}, "e_who", "both")
    done, more = _buttons("Add event")
    if done or more:
        if not title.strip():
            st.error("Give the event a name.")
            return
        if run(repo.add_event, title.strip(), day, who):
            _finish(f"Event added: {title.strip()[:40]}", more)
        else:
            _fail("Could not add the event.")


def _expense(repo: Repository, me: str) -> None:
    desc = st.text_input("What for?", key=_k("x_desc"), placeholder="e.g. Groceries")
    amount = st.text_input("Amount ($)", key=_k("x_amt"), placeholder="45.20")
    payers = {"nick": "Nick", "natalie": "Natalie"}
    paid_by = _chips("Who paid?", payers, "x_who", me if me in payers else "nick")
    done, more = _buttons("Add expense")
    if done or more:
        try:
            cents = parse_cents(amount)
        except ValueError as exc:
            st.error(str(exc))
            return
        if run(repo.add_expense, today(), desc.strip(), cents, paid_by):
            _finish("Expense added", more)
        else:
            _fail("Could not add the expense (is there a description?).")


@st.dialog("Quick add")
def quick_add(repo: Repository, me: str, start: str = "Task") -> None:
    start = start if start in KINDS else "Task"
    kind = st.segmented_control("Type", list(KINDS), default=start, key="qa_kind",
                                width="stretch", label_visibility="collapsed",
                                format_func=lambda k: f"{KIND_ICONS[k]} {k}") or "Task"
    try:
        if kind == "Task":
            _task(repo, me)
        elif kind == "Grocery":
            _grocery(repo)
        elif kind == "Event":
            _event(repo)
        else:
            _expense(repo, me)
    except RepositoryError as exc:
        st.error(friendly(exc))



def cta(label: str, kind: str, key: str) -> None:
    """A real button for an empty state: opens the quick-add sheet on the right tab."""
    repo, me = state.current_repo(), state.current_user()
    if repo is None or me is None:
        return
    if st.button(label, icon=":material/add:", key=key, type="primary", width="stretch"):
        quick_add(repo, me, kind)
