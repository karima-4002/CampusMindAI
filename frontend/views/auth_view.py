"""Clean centered SaaS Authentication Portal: Student Sign In, Registration, Admin Login."""

import re

import streamlit as st

from frontend.api_client import APIError, BackendClient

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _store_session(auth_payload: dict, default_page: str) -> None:
    st.session_state["auth_token"] = auth_payload["access_token"]
    st.session_state["current_user"] = auth_payload["user"]
    st.session_state["nav_page"] = default_page
    st.session_state["active_conversation_id"] = None


def render_auth_view(client: BackendClient) -> None:
    """Render balanced, centered SaaS authentication experience."""
    health: dict = {}
    backend_error = None
    try:
        health = client.health()
    except APIError as exc:
        backend_error = str(exc)

    _, center_col, _ = st.columns([1.05, 1.5, 1.05])

    with center_col:
        st.html(
            '<div style="text-align:center; padding: 0.75rem 0 1.25rem 0;">'
            '<div style="width:46px; height:46px; border-radius:12px; background:#0f172a; color:#ffffff;'
            " display:inline-flex; align-items:center; justify-content:center; font-weight:800; font-size:0.95rem;"
            ' box-shadow:0 6px 18px rgba(15,23,42,0.14); margin-bottom:0.75rem;">SU</div>'
            '<h1 style="margin:0; font-size:1.6rem; font-weight:800; color:#0f172a;">Smart University Assistant</h1>'
            '<p style="margin:0.35rem 0 0 0; font-size:0.9rem; color:#64748b;">'
            "AI-Powered University Information System &middot; Verified Academic RAG</p>"
            "</div>"
        )

        if backend_error:
            st.error(backend_error)

        with st.container(border=True):
            tab_student, tab_register, tab_admin = st.tabs(
                ["Student Sign In", "Create Account", "Admin Portal"]
            )

            with tab_student:
                st.write("")
                email = st.text_input(
                    "University Email",
                    placeholder="student@university.edu",
                    key="stu_login_email",
                )
                show_stu_pw = st.session_state.get("stu_login_show_pw", False)
                password = st.text_input(
                    "Password",
                    type="default" if show_stu_pw else "password",
                    placeholder="Enter your password",
                    key="stu_login_pw",
                )
                st.checkbox("Show password", value=False, key="stu_login_show_pw")

                if email and not EMAIL_PATTERN.match(email.strip()):
                    st.caption(":orange[Enter a valid email address (e.g., name@university.edu).]")

                if st.button(
                    "Sign in",
                    key="stu_login_btn",
                    type="primary",
                    use_container_width=True,
                ):
                    if not email.strip() or not password:
                        st.warning("Please enter both your email and password.")
                    elif not EMAIL_PATTERN.match(email.strip()):
                        st.warning("Please enter a valid university email address.")
                    else:
                        try:
                            with st.spinner("Signing in..."):
                                data = client.login(email.strip(), password)
                            if data["user"]["role"] != "student":
                                st.error(
                                    "This is an Administrator account. Switch to the Admin Portal tab."
                                )
                            else:
                                _store_session(data, "AI Assistant")
                                st.rerun()
                        except APIError as exc:
                            st.error(f"Sign in failed: {exc}")

            with tab_register:
                st.write("")
                r1, r2 = st.columns(2)
                with r1:
                    reg_name = st.text_input(
                        "Full Name *", placeholder="Sara Ahmed", key="reg_name"
                    )
                    reg_email = st.text_input(
                        "University Email *",
                        placeholder="sara@university.edu",
                        key="reg_email",
                    )
                    reg_dept = st.text_input(
                        "Department", placeholder="Computer Science", key="reg_dept"
                    )
                with r2:
                    reg_sid = st.text_input(
                        "Student ID *", placeholder="SU-2026-0142", key="reg_sid"
                    )
                    reg_sem = st.text_input("Semester", placeholder="Semester 5", key="reg_sem")
                    reg_pw = st.text_input(
                        "Password *",
                        type=(
                            "default" if st.session_state.get("reg_show_pw", False) else "password"
                        ),
                        placeholder="Min 6 characters",
                        key="reg_pw",
                    )

                st.checkbox("Show password", value=False, key="reg_show_pw")

                if reg_email and not EMAIL_PATTERN.match(reg_email.strip()):
                    st.caption(":orange[Enter a valid university email address.]")
                if reg_pw and len(reg_pw) < 6:
                    st.caption(":orange[Password must be at least 6 characters.]")

                if st.button(
                    "Create Student Account",
                    key="reg_submit_btn",
                    type="primary",
                    use_container_width=True,
                ):
                    if not all([reg_name.strip(), reg_email.strip(), reg_sid.strip(), reg_pw]):
                        st.warning(
                            "Full Name, Student ID, University Email, and Password are required."
                        )
                    elif not EMAIL_PATTERN.match(reg_email.strip()):
                        st.warning("Please enter a valid university email address.")
                    elif len(reg_pw) < 6:
                        st.warning("Password must be at least 6 characters long.")
                    else:
                        try:
                            with st.spinner("Creating account..."):
                                data = client.register_student(
                                    full_name=reg_name.strip(),
                                    email=reg_email.strip(),
                                    password=reg_pw,
                                    student_id=reg_sid.strip(),
                                    department=reg_dept.strip() or None,
                                    semester=reg_sem.strip() or None,
                                )
                            _store_session(data, "AI Assistant")
                            st.rerun()
                        except APIError as exc:
                            st.error(f"Registration failed: {exc}")

            with tab_admin:
                st.write("")
                adm_email = st.text_input(
                    "Administrator Email",
                    placeholder="admin@university.edu",
                    key="adm_login_email",
                )
                adm_pw = st.text_input(
                    "Password",
                    type=(
                        "default"
                        if st.session_state.get("adm_login_show_pw", False)
                        else "password"
                    ),
                    placeholder="Enter administrator password",
                    key="adm_login_pw",
                )
                st.checkbox("Show password", value=False, key="adm_login_show_pw")

                if st.button(
                    "Sign in as Administrator",
                    key="adm_login_btn",
                    type="primary",
                    use_container_width=True,
                ):
                    if not adm_email.strip() or not adm_pw:
                        st.warning("Please enter administrator email and password.")
                    else:
                        try:
                            with st.spinner("Verifying administrator access..."):
                                data = client.admin_login(adm_email.strip(), adm_pw)
                            _store_session(data, "Overview & Analytics")
                            st.rerun()
                        except APIError as exc:
                            st.error(f"Sign in failed: {exc}")

        if health:
            rag = health.get("rag", {})
            db = health.get("database", {})
            db_state = "MySQL Connected" if db.get("connected") else "DB Offline"
            vec_count = rag.get("vector_count", 0)
            st.markdown(
                f"<div style='text-align:center; color:#64748b; font-size:0.78rem; margin-top:0.85rem;'>"
                f"System Status: {db_state} &middot; {vec_count} Indexed Knowledge Vectors &middot; "
                f"{rag.get('gemini_model', 'Gemini AI')}"
                f"</div>",
                unsafe_allow_html=True,
            )
