"""Household app entry point: navigation, dev banner, login gate."""
from __future__ import annotations

import streamlit as st

from core.repo import Prefs
from ui import nav, quick_dialog, state, theme
from views import (
    activity,
    archive,
    dashboard,
    events,
    expenses,
    grocery,
    login,
    meals,
    more,
    notes,
    search,
    settings,
    stats,
    tasks,
)

MODULES = {m.__name__.split('.')[-1]: m for m in (
    activity, archive, dashboard, events, expenses, grocery, meals, more,
    notes, search, settings, stats, tasks)}


def _nav_links(pages: dict[str, st.Page]) -> None:
    for path in nav.TABS:
        page = pages[path]
        st.page_link(page, label=page.title, icon=page.icon, width="stretch")


def _chrome(pages: dict[str, st.Page], here: str) -> None:
    """Desktop: left sidebar. Phone: slim rail (same 5 items) with a round "+" at its top.

    CSS decides which is visible; both exist in the DOM. Only one "+" can be clicked per run.
    """
    with st.sidebar:
        st.markdown('<div class="hh-brand">Home</div>', unsafe_allow_html=True)
        add_side = st.button("New", icon=":material/add:", key="side_add", type="primary",
                             width="stretch", help="Quick add")
        _nav_links(pages)
    with st.container(key="tabbar"):
        add_rail = st.button("", icon=":material/add:", key="rail_add", help="Quick add")
        _nav_links(pages)
    if add_side or add_rail:
        repo, me = state.current_repo(), state.current_user()
        if repo is not None and me is not None:
            quick_dialog.quick_add(repo, me, "Grocery" if here == "Grocery" else "Task")


def main() -> None:
    st.set_page_config(page_title="Home", page_icon=":house:", layout="wide",
                       initial_sidebar_state="expanded")
    if state.dev_mode():
        st.warning("DEV MODE: local SQLite data, no cloud, no real login.")
    elif not state.cloud_configured():
        st.error(
            "App is not configured: set SUPABASE_URL, SUPABASE_KEY, NICK_EMAIL and "
            "NATALIE_EMAIL in the app secrets. (For local testing set HOME_APP_DEV=1.)"
        )
        st.stop()
    state.refresh_session()
    signed_in = state.current_repo() is not None
    prefs = state.prefs() if signed_in else Prefs()
    theme.inject(prefs.accent, prefs.compact)
    if not signed_in:
        stubs = [
            st.Page(nav.login_stub(login.render, path), title=title,
                    url_path=path + "_home" if n == 0 else path, default=(n == 0))
            for n, (_g, title, _i, path, _m) in enumerate(nav.PAGES)
        ]
        # The default page is served at "/", so its own /path would be "Page not found":
        # register an alias for it too.
        first = nav.PAGES[0]
        stubs.append(st.Page(nav.login_stub(login.render, first[3] + "_alias"), title=first[1],
                             url_path=first[3]))
        st.navigation(stubs, position="hidden").run()
        return
    start = prefs.start_page if prefs.start_page in nav.url_paths() else nav.PAGES[0][3]
    pages = {
        path: st.Page(MODULES[module].render, title=title, icon=icon,
                      url_path=path + "_home" if path == start else path, default=(path == start))
        for _g, title, icon, path, module in nav.PAGES
    }
    st.session_state[nav.PAGES_KEY] = pages
    # Streamlit serves the default page at "/", so /<its path> would be "Page not found"
    # (old bookmarks, home-screen shortcuts): add an alias that renders the same page.
    default_row = next(r for r in nav.PAGES if r[3] == start)
    alias = nav.login_stub(MODULES[default_row[4]].render, default_row[3] + "_alias")
    alias_page = st.Page(alias, title=default_row[1], icon=default_row[2],
                         url_path=default_row[3])
    current = st.navigation([*pages.values(), alias_page], position="hidden")
    current.run()
    _chrome(pages, current.title)


main()
