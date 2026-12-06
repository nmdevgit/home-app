"""Tasks page: schedule groups, subtasks, edit, archive (quick add is the + button)."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta

import streamlit as st

from core.repo import Repository, Task
from ui import quick_dialog, state, theme
from ui.common import bump, confirm_delete, gkey, load, run, set_undo, show_flash, today
from ui.grouping import (
    DUE_FILTERS,
    SCHEDULE_ORDER,
    due_counts,
    filter_by_due,
    filter_tasks,
    group_schedule,
    search_tasks,
    sort_tasks,
)
from ui.taskui import _fields, load_subtasks, move_overdue_bar, task_card, widgets

LIMIT = 300


def _do_add(repo: Repository, prefix: str) -> None:
    f = _fields(prefix)
    if run(repo.add_task, f["title"], f["assignee"], f["due_date"], f["recurrence"],
           f["notes"], f["priority"], f["rotate"], ok="Task added."):
        bump("ta")  # next run builds brand-new, empty widgets


def _add_form(repo: Repository) -> None:
    prefix = gkey("ta", "ta")
    with st.expander("Add a task with details", icon=":material/add_task:"):
        widgets(prefix, None)
        st.button("Add task", type="primary", width="stretch",
                  on_click=_do_add, args=(repo, prefix), key=f"{prefix}_submit")


def _render_groups(repo: Repository, shown: list[Task], status: str | None) -> None:
    now = today()
    subs = load_subtasks(repo, shown)
    if status == "Done":
        theme.section("Done", len(shown))
        for task in shown:
            task_card(repo, task, "tasks", now, subs.get(task.id, []))
        return
    titles = dict(SCHEDULE_ORDER)
    for key, items in group_schedule(shown, now).items():
        theme.section(titles[key], len(items), "bad" if key == "overdue" else "")
        if key == "overdue":
            move_overdue_bar(repo, items, now, "tasks")
        for task in items:
            task_card(repo, task, "tasks", now, subs.get(task.id, []))


def _due_filter(shown: list[Task], now: date, done_view: bool) -> list[Task]:
    """'All / Overdue / Today ...' chips with live counts; only buckets that have tasks appear."""
    counts = due_counts(shown, now)
    if done_view or len(counts) < 2:
        return shown
    keys = ["all", *[k for k, _ in DUE_FILTERS if k in counts]]
    names = dict(DUE_FILTERS)
    labels = {"all": f"All ({len(shown)})"} | {k: f"{names[k]} ({counts[k]})" for k in keys[1:]}
    pick = st.pills("Due", keys, default="all", key="t_due", selection_mode="single",
                    format_func=labels.get, label_visibility="collapsed")
    return filter_by_due(shown, now, pick)


def _selected(shown: list[Task]) -> list[str]:
    return [t.id for t in shown if st.session_state.get(f"sel_{t.id}")]


def _clear_selection(shown_ids: list[str]) -> None:
    for task_id in shown_ids:
        st.session_state[f"sel_{task_id}"] = False


def _bulk(repo: Repository, action: str, ids: list[str], all_ids: list[str],
          value: object = None) -> None:
    if not ids:
        st.session_state["_flash"] = [("error", "Select at least one task.")]
        return
    ok = False
    if action == "done":
        ok = run(repo.bulk_complete_tasks, ids, ok=f"Completed {len(ids)}.")
    elif action == "assign":
        ok = run(repo.bulk_update_tasks, ids, assignee=value, ok=f"Assigned {len(ids)}.")
    elif action == "tomorrow":
        ok = run(repo.bulk_update_tasks, ids, due_date=today() + timedelta(days=1),
                 ok=f"Moved {len(ids)} to tomorrow.")
    elif action == "archive":
        ok = run(repo.bulk_archive_tasks, ids, ok=f"Archived {len(ids)}. You can restore them.")
        if ok:
            set_undo("bulk_tasks", ids, f"{len(ids)} task(s)")
    if ok:
        _clear_selection(all_ids)


def _select_mode(repo: Repository, shown: list[Task], now: date) -> None:
    """Checkbox list plus a bulk action bar (the bar is filled after the list is drawn)."""
    bar = st.container(key="card_bulkbar")
    all_ids = [t.id for t in shown]
    for task in shown:
        due = f"  ({task.due_date:%d %b})" if task.due_date else ""
        st.checkbox(f"{task.title}{due}", key=f"sel_{task.id}")
    ids = _selected(shown)
    with bar:
        st.caption(f"{len(ids)} selected")
        with st.container(horizontal=True, key="chips_bulk"):
            st.button("Done", icon=":material/check:", key="bk_done", width="content",
                      on_click=_bulk, args=(repo, "done", ids, all_ids))
            st.button("Tomorrow", icon=":material/event:", key="bk_tom", width="content",
                      on_click=_bulk, args=(repo, "tomorrow", ids, all_ids))
            with st.popover("Assign", icon=":material/person:", width="content"):
                for who in ("nick", "natalie", "either"):
                    st.button(who.title(), key=f"bk_as_{who}", width="stretch",
                              on_click=_bulk, args=(repo, "assign", ids, all_ids, who))
            st.button("Archive", icon=":material/inventory_2:", key="bk_arch", width="content",
                      on_click=_bulk, args=(repo, "archive", ids, all_ids))
            if ids:
                confirm_delete("bulk", _delete_selected_action(repo, ids, all_ids),
                               what=f"{len(ids)} task(s)", ok=f"Deleted {len(ids)}.",
                               block=False)


def _delete_selected_action(
    repo: Repository, ids: list[str], all_ids: list[str]
) -> Callable[[], None]:
    def go() -> None:
        repo.bulk_delete_tasks(ids)
        _clear_selection(all_ids)
    return go


def _restore(repo: Repository, task_id: str) -> None:
    run(repo.restore_task, task_id, ok="Task restored.")


def _archived_section(repo: Repository) -> None:
    """Archived tasks, restorable right where tasks live."""
    archived: list[Task] = load(lambda: repo.list_archived_tasks(limit=LIMIT))
    if not archived:
        return
    with st.expander(f"Archived ({len(archived)}) - tap Restore to bring a task back",
                     icon=":material/inventory_2:"):
        for task in archived:
            left, right = st.columns([3, 2], vertical_alignment="center")
            left.write(task.title)
            right.button("Restore", key=f"tr_{task.id}", icon=":material/restore:",
                         on_click=_restore, args=(repo, task.id), width="stretch")


def render() -> None:
    repo, me = state.current_repo(), state.current_user()
    if repo is None or me is None:
        return
    st.title("Tasks")
    show_flash()
    _add_form(repo)
    query = st.text_input("Search", key="t_search", placeholder="Search title or notes",
                          label_visibility="collapsed")
    with st.container(horizontal=True, key="chips_filters"):
        scope = st.segmented_control("Show", ["Mine", "All"], default="All", key="t_scope")
        status = st.segmented_control("Status", ["Open", "Done"], default="Open", key="t_status")
    tasks: list[Task] = load(lambda: repo.list_tasks(include_done=True, limit=LIMIT))
    now_day = today()
    shown = filter_tasks(tasks, me, scope != "All", status == "Done")
    shown = sort_tasks(search_tasks(shown, query))
    shown = _due_filter(shown, now_day, status == "Done")
    term = (query or "").strip()
    if shown and term:
        st.caption(f"{len(shown)} match{'' if len(shown) == 1 else 'es'} for '{term[:40]}'")
    if not shown and term:
        theme.empty(f"No task matches '{term[:40]}'",
                    "Try a shorter word, or clear the search to see everything.")
    elif not shown:
        theme.empty("Nothing here", "Add a task and it shows up here.")
        quick_dialog.cta("Add a task", "Task", "cta_tasks")
    elif st.toggle("Select several", key="t_select"):
        _select_mode(repo, shown, now_day)
        return
    else:
        _render_groups(repo, shown, status)
    _archived_section(repo)
