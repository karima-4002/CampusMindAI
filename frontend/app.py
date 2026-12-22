"""Streamlit entrypoint for Smart University Assistant."""

import sys
from pathlib import Path

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from frontend.api_client import APIError, BackendClient  # noqa: E402
from frontend.styles import inject_styles  # noqa: E402
from frontend.views.admin_view import render_admin_portal  # noqa: E402
from frontend.views.auth_view import render_auth_view  # noqa: E402
from frontend.views.student_view import render_student_portal  # noqa: E402

st.set_page_config(
    page_title="Smart University Assistant",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded" if st.session_state.get("auth_token") else "collapsed",
)


def main() -> None:
    """Route user to Auth, Student Portal, or Administrator Portal based on JWT session."""
    inject_styles()

    token = st.session_state.get("auth_token")
    user = st.session_state.get("current_user")
    client = BackendClient(token=token)

    if token and user:
        if "session_verified" not in st.session_state:
            try:
                user = client.get_me()
                st.session_state["current_user"] = user
                st.session_state["session_verified"] = True
            except APIError:
                for k in ["auth_token", "current_user", "session_verified", "nav_page"]:
                    st.session_state.pop(k, None)
                user = None
                token = None

    if not token or not user:
        render_auth_view(client)
        return

    if user.get("role") == "admin":
        render_admin_portal(client, user)
    else:
        render_student_portal(client, user)


if __name__ == "__main__":
    main()
