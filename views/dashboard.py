"""Today page: greeting + progress ring, week strip, the selected day's timeline."""
from __future__ import annotations

from datetime import date, datetime

import streamlit as st

from core import clock
from core.repo import EventOccurrence, Meal, Repository, Task
from core.rules import expense_balance_cents
from ui import nav, planner, quick_dialog, state, theme
from ui.common import load, now_local, show_flash, today
from ui.grouping import bucket_of
from ui.money import format_cents
from ui.taskui import load_subtasks, move_overdue_bar, task_card

ATTENTION_MAX = 5


def greeting(hour: int, name: str) -> str:
    part = "morning" if hour < 12 else "afternoon" if hour < 17 else "evening"
    return f"Good {part}, {name}"


def done_today_count(done: list[Task], now: date) -> int:
    zone = clock.get_zone(state.secret("APP_TZ") or None)
    count = 0
    for task in done:
        if task.completed_at and task.completed_at.astimezone(zone).date() == now:
            count += 1
    return count


def _split(open_tasks: list[Task], now: date) -> tuple[list[Task], list[Task], list[Task]]:
    overdue, due_today, attention = [], [], []
    for task in open_tasks:
        bucket = bucket_of(task, now)
        if bucket == "overdue":
            overdue.append(task)
        elif bucket == "today":
            due_today.append(task)
        elif task.priority == "high":
            attention.append(task)
    return overdue, due_today, attention[:ATTENTION_MAX]


def _task_cards(repo: Repository, tasks: list[Task], prefix: str, now: date) -> None:
    subs = load_subtasks(repo, tasks)
    for task in sorted(tasks, key=lambda t: (t.due_date or date.max, t.title.lower())):
        task_card(repo, task, prefix, now, subs.get(task.id, []), details=False)


def _dinner_card(repo: Repository, now: date) -> None:
    meals: list[Meal] = load(lambda: repo.list_meals(now, now, limit=20))
    dinners = [m for m in meals if m.slot == "dinner"]
    theme.section("Tonight's dinner")
    with st.container(key="card_dash_dinner"):
        if not dinners:
            st.caption("Nothing planned yet.")
            pages = st.session_state.get(nav.PAGES_KEY, {})
            if "meals" in pages:
                st.page_link(pages["meals"], label="Plan this week's meals",
                             icon=":material/restaurant:")
        for meal in dinners:
            st.write(f"**{meal.title}**")


def _tiles(repo: Repository, open_tasks: list[Task], now: date) -> None:
    left = sum(1 for t in open_tasks if t.due_date and t.due_date <= now)
    overdue = sum(1 for t in open_tasks if t.due_date and t.due_date < now)
    balance = expense_balance_cents(load(lambda: repo.list_expenses(limit=500)))
    owed = "Square" if balance == 0 else format_cents(abs(balance))
    theme.tiles([(str(left), "left today", "accent"),
                 (str(overdue), "overdue", "bad" if overdue else "neutral"),
                 (owed, "owed" if balance else "expenses", "neutral")])


def _shortcuts() -> None:
    pages = st.session_state.get(nav.PAGES_KEY, {})
    pins = [p for p in state.prefs().pinned if p in pages]
    if not pins:
        return
    with st.container(horizontal=True, key="chips_pins"):
        for path in pins:
            page = pages[path]
            st.page_link(page, label=page.title, icon=page.icon, width="content")


def _coming_up(repo: Repository, now: date) -> None:
    events: list[EventOccurrence] = load(lambda: repo.upcoming_events(now, 14, 6))
    if not events:
        return
    theme.section("Coming up", len(events))
    with st.container(key="card_dash_coming"):
        for occ in events:
            st.markdown(f"**{occ.event.title}**")
            theme.pills(theme.badge("Event", "natalie"), theme.due_badge(occ.on, now))


def _recent(repo: Repository) -> None:
    from views.activity import activity_line, feed

    items = feed(repo, 5, days=7)[:5]
    if not items:
        return
    theme.section("Recently")
    with st.container(key="card_dash_recent"):
        for item in items:
            st.markdown(activity_line(item))


def _day_events(repo: Repository, day: date) -> None:
    occs: list[EventOccurrence] = load(lambda: repo.list_events(day, day, limit=20))
    for occ in occs:
        with st.container(key=f"card_dash_ev_{occ.event.id}__either"):
            st.markdown(f"**{occ.event.title}**")
            theme.pills(theme.badge("Event", "natalie"),
                        theme.badge(f"{occ.event.start_time:%H:%M}") if occ.event.start_time
                        else "")


def render() -> None:
    repo, me = state.current_repo(), state.current_user()
    if repo is None or me is None:
        return
    now, clock_now = today(), now_local()
    show_flash()
    open_tasks: list[Task] = load(lambda: repo.list_tasks(include_done=False, limit=300))
    start = datetime.combine(now, datetime.min.time(), tzinfo=clock_now.tzinfo)
    done = load(lambda: repo.list_done_tasks(start, limit=200))
    overdue, due_today, attention = _split(open_tasks, now)
    finished = done_today_count(done, now)
    total = finished + len(overdue) + len(due_today)
    planner.hero(greeting(clock_now.hour, me.title()), f"{now:%A, %d %B %Y}", finished, total)
    selected = planner.day_strip("today", now)
    if selected != now:
        theme.section(f"{selected:%A %d %b}")
        day_tasks = [t for t in open_tasks if t.due_date == selected]
        if day_tasks:
            _task_cards(repo, day_tasks, "dash_day", now)
        else:
            theme.empty("Nothing scheduled", "A free day.")
        _day_events(repo, selected)
        return
    _tiles(repo, open_tasks, now)
    _shortcuts()
    # Desktop: tasks on the left, context on the right. Phone: the columns stack (see theme CSS).
    with st.container(key="today_cols"):
        left, right = st.columns([3, 2], gap="large")
    with left:
        if overdue:
            theme.section("Overdue", len(overdue), "bad")
            move_overdue_bar(repo, overdue, now, "today")
            _task_cards(repo, overdue, "dash_over", now)
        theme.section("Due today", len(due_today))
        if due_today:
            _task_cards(repo, due_today, "dash_today", now)
        else:
            theme.empty("Nothing due today", "Enjoy it, or add something for today.")
            quick_dialog.cta("Add a task", "Task", "cta_today")
        _day_events(repo, now)
        if attention:
            theme.section("Needs attention", len(attention))
            _task_cards(repo, attention, "dash_attn", now)
    with right:
        _coming_up(repo, now)
        _dinner_card(repo, now)
        _recent(repo)
