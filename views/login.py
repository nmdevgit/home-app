"""Login page: email/password (cloud) or person picker (dev mode)."""
from __future__ import annotations

import streamlit as st

from core.errors import RepositoryError
from ui import state, theme
from ui.common import LABELS, friendly


def _dev_login() -> None:
    st.info("Pick who you are. No password needed in dev mode.")
    person = st.radio("I am", ["nick", "natalie"], format_func=LABELS.get, horizontal=True)
    if st.button("Continue", type="primary", width="stretch"):
        state.start_dev_session(person)
        st.rerun()


def _cloud_login() -> None:
    with st.container(key="card_login"):
        with st.form("login"):
            email = st.text_input("Email", autocomplete="email", placeholder="you@example.com")
            password = st.text_input("Password", type="password",
                                     autocomplete="current-password")
            submitted = st.form_submit_button("Sign in", type="primary", width="stretch")
    if not submitted:
        return
    missing = [name for name, value in (("email", email), ("password", password)) if not value]
    if missing:
        st.error(f"Enter your {' and '.join(missing)} to sign in.")
        return
    try:
        with st.spinner("Signing in..."):
            state.start_cloud_session(email, password)
    except RepositoryError as exc:
        st.error(friendly(exc))
        return
    st.rerun()


def render() -> None:
    theme.html_block('<div class="hh-login-brand">Home</div>'
                     '<div class="hh-login-sub">Your shared list for tasks, groceries and the '
                     "week ahead.</div>")
    st.caption("Session expired or new device? Sign in again to continue where you were.")
    if state.dev_mode():
        _dev_login()
    else:
        _cloud_login()
