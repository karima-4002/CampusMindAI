"""Modern SaaS Student Portal: AI-first Workspace, Dashboard, History, Knowledge Base, Profile."""

import html

import streamlit as st

from frontend.api_client import APIError, BackendClient
from frontend.styles import (
    render_ai_message,
    render_page_header,
    render_sidebar_user_chip,
    render_status_badge,
    render_thinking_indicator,
    render_user_message,
)

STUDENT_PAGES = [
    "AI Assistant",
    "Conversation History",
    "Profile",
]

SUGGESTED_QUESTIONS = [
    (
        "Attendance Policy",
        "What is the minimum attendance requirement to sit for final examinations?",
    ),
    (
        "Merit Scholarships",
        "What GPA is required for the Dean's Merit Scholarship and how much does it cover?",
    ),
    (
        "Academic Probation",
        "What is the minimum CGPA to remain in good academic standing and avoid probation?",
    ),
    (
        "Library & Support",
        "What are the Central University Library opening hours and book borrowing limits?",
    ),
]


def _render_assistant_workspace(client: BackendClient, user: dict) -> None:
    """Chat-centric AI workspace inspired by Claude/Perplexity/ChatGPT SaaS interfaces."""
    docs: list[dict] = []
    health: dict = {}
    try:
        docs = client.list_documents()
        health = client.health()
    except APIError:
        pass

    gemini_ready = health.get("rag", {}).get("gemini_configured", False)
    active_conv_id = st.session_state.get("active_conversation_id")
    messages: list[dict] = []
    conv_title = "New Conversation"

    if active_conv_id is not None:
        try:
            conv_detail = client.get_conversation(active_conv_id)
            conv_title = conv_detail.get("title", "Conversation")
            messages = conv_detail.get("messages", [])
        except APIError:
            st.session_state["active_conversation_id"] = None
            active_conv_id = None

    # Minimal SaaS top header bar
    h_left, h_mid, h_right = st.columns([3.8, 1.3, 1.1])
    with h_left:
        st.markdown(
            f"<div style='display:flex; align-items:center; gap:0.6rem; padding-top:0.2rem;'>"
            f"<span style='font-weight:700; font-size:1.15rem; color:#0f172a;'>"
            f"{html.escape(conv_title)}</span>"
            f"{render_status_badge('Ready' if gemini_ready else 'Key Missing')}"
            f"</div>",
            unsafe_allow_html=True,
        )
    with h_mid:
        with st.popover(f"Sources ({len(docs)})", use_container_width=True):
            st.markdown("**Official University Documents**")
            if not docs:
                st.caption("No documents indexed yet.")
            else:
                for d in docs:
                    st.markdown(f"- **{d['title']}** (`{d['filename']}`, {d['page_count']}p)")
    with h_right:
        if st.button("New Chat", key="chat_new_btn", use_container_width=True):
            st.session_state["active_conversation_id"] = None
            st.rerun()

    st.divider()

    if not gemini_ready:
        st.warning(
            "Google Gemini API key (`GEMINI_API_KEY`) is not configured in `.env`. "
            "Add your key to enable live AI answer generation."
        )

    # Empty State + Directly Clickable Prompt Cards (no disconnected HTML/button pairs)
    if not messages:
        first_name = user["full_name"].split()[0]
        st.html(
            f'<div class="sua-empty-hero">'
            f'<div class="sua-empty-emblem" style="font-size:1.25rem; font-weight:700;">✦</div>'
            f"<h2>How can I help you today, {html.escape(first_name)}?</h2>"
            f"<p>Ask questions about university regulations, exams, scholarships, or campus services. "
            f"Every answer is grounded strictly in {len(docs)} official university document(s).</p>"
            f"</div>"
        )

        st.markdown('<div class="sua-prompt-wrap">', unsafe_allow_html=True)
        r1 = st.columns(2, gap="medium")
        r2 = st.columns(2, gap="medium")
        slots = [r1[0], r1[1], r2[0], r2[1]]
        for idx, (topic, q_text) in enumerate(SUGGESTED_QUESTIONS):
            with slots[idx]:
                if st.button(
                    f"**{topic}**\n\n{q_text}",
                    key=f"suggested_card_{idx}",
                    use_container_width=True,
                ):
                    st.session_state["pending_question"] = q_text
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    # Render conversation history bubbles cleanly
    st.markdown('<div class="sua-chat-stream">', unsafe_allow_html=True)
    latest_msg_id = st.session_state.pop("expand_sources_msg_id", None)
    for idx, msg in enumerate(messages):
        if msg["role"] == "user":
            render_user_message(msg["content"])
        else:
            is_latest = (msg.get("id") == latest_msg_id) or (
                latest_msg_id is None and idx == len(messages) - 1
            )
            render_ai_message(
                content=msg["content"],
                grounded=msg.get("grounded", True),
                model_used=msg.get("model_used"),
                sources=msg.get("sources") or [],
                expand_sources=is_latest,
            )
    st.markdown("</div>", unsafe_allow_html=True)

    # Chat Input with native attachment button
    chat_val = st.chat_input(
        "Ask about university rules, exams, scholarships, or campus services...",
        accept_file=True,
        file_type=["pdf", "txt"],
    )
    pending = st.session_state.pop("pending_question", None)

    user_query: str | None = pending
    attached_names: list[str] = []
    if chat_val is not None:
        if isinstance(chat_val, str):
            user_query = chat_val.strip()
        else:
            user_query = (getattr(chat_val, "text", "") or "").strip()
            attached_files = getattr(chat_val, "files", []) or []
            attached_names = [f.name for f in attached_files]

    if attached_names and not user_query:
        st.info(
            f"Attached `{', '.join(attached_names)}`. Official knowledge base files are managed by "
            "Administrators—type your question below to search official university documents."
        )
        return

    if user_query:
        if attached_names:
            st.caption(
                f"Answering strictly from official university documents "
                f"(attachment `{', '.join(attached_names)}` not indexed)."
            )

        render_user_message(user_query)

        thinking_slot = st.empty()
        thinking_slot.html(
            '<div class="sua-ai-row"><div class="sua-ai-bubble">'
            + render_thinking_indicator("Recherche dans les documents officiels et rédaction...")
            + "</div></div>"
        )
        try:
            resp = client.ask_question(
                question=user_query,
                conversation_id=active_conv_id,
            )
            thinking_slot.empty()
            st.session_state["active_conversation_id"] = resp["conversation_id"]
            st.session_state["expand_sources_msg_id"] = resp["assistant_message"]["id"]
            st.rerun()
        except APIError as exc:
            thinking_slot.empty()
            st.error(f"Could not generate response: {exc}")


def _render_history(client: BackendClient) -> None:
    render_page_header(
        "Conversation History",
        "Reopen previous AI Assistant sessions saved in MySQL.",
    )
    try:
        convs = client.list_conversations()
    except APIError as exc:
        st.error(str(exc))
        return

    if not convs:
        st.html(
            '<div class="sua-empty-hero">'
            '<div class="sua-empty-emblem" style="font-size:1.1rem; font-weight:700;">AI</div>'
            "<h2>No conversations yet</h2>"
            "<p>Ask your first question in the AI Assistant and your thread will be saved here.</p>"
            "</div>"
        )
        _, mid, _ = st.columns([1.5, 1, 1.5])
        with mid:
            if st.button("Start a Conversation", type="primary", use_container_width=True):
                st.session_state["nav_page"] = "AI Assistant"
                st.rerun()
        return

    search = st.text_input("Search conversations", placeholder="Filter by topic...")
    filtered = [c for c in convs if not search.strip() or search.lower() in c["title"].lower()]

    for conv in filtered:
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 1, 1])
            with c1:
                st.markdown(f"**{conv['title']}**")
                st.caption(
                    f"{conv['message_count']} message(s) • Updated {conv['updated_at'][:19].replace('T', ' ')}"
                )
            with c2:
                if st.button(
                    "Open", key=f"hist_open_{conv['id']}", type="primary", use_container_width=True
                ):
                    st.session_state["active_conversation_id"] = conv["id"]
                    st.session_state["nav_page"] = "AI Assistant"
                    st.rerun()
            with c3:
                if st.button("Delete", key=f"hist_del_{conv['id']}", use_container_width=True):
                    try:
                        client.delete_conversation(conv["id"])
                        if st.session_state.get("active_conversation_id") == conv["id"]:
                            st.session_state["active_conversation_id"] = None
                        st.rerun()
                    except APIError as exc:
                        st.error(str(exc))


def _render_profile(client: BackendClient, user: dict) -> None:
    render_page_header("Profile", "Manage your personal university account details.")
    with st.container(border=True):
        c1, c2 = st.columns(2)
        with c1:
            full_name = st.text_input("Full Name", value=user.get("full_name", ""))
            st.text_input("University Email", value=user.get("email", ""), disabled=True)
            st.text_input("Student ID", value=user.get("student_id") or "", disabled=True)
        with c2:
            department = st.text_input("Department", value=user.get("department") or "")
            semester = st.text_input("Semester", value=user.get("semester") or "")
            st.text_input("Account Role", value=user.get("role", "student").title(), disabled=True)

        if st.button("Save Changes", type="primary"):
            if not full_name.strip():
                st.warning("Full Name cannot be empty.")
            else:
                try:
                    updated = client.update_profile(
                        full_name=full_name.strip(),
                        department=department.strip() or None,
                        semester=semester.strip() or None,
                    )
                    st.session_state["current_user"] = updated
                    st.success("Profile updated successfully.")
                    st.rerun()
                except APIError as exc:
                    st.error(f"Update failed: {exc}")


def render_student_portal(client: BackendClient, user: dict) -> None:
    """Render clean light SaaS sidebar and Student Portal workspace."""
    if user.get("role") != "student":
        st.error("Access denied: Student portal requires a student account.")
        return

    with st.sidebar:
        st.html(
            '<div style="display:flex; align-items:center; gap:0.55rem; margin-bottom:0.85rem;">'
            '<div style="width:30px; height:30px; border-radius:8px; background:#0f172a;'
            " display:flex; align-items:center; justify-content:center; color:#ffffff;"
            ' font-weight:800; font-size:0.75rem;">SU</div>'
            "<div>"
            '<div style="font-weight:700; font-size:0.94rem; color:#0f172a; line-height:1.1;">Smart University</div>'
            '<div style="font-size:0.72rem; color:#64748b;">Student Workspace</div>'
            "</div></div>"
        )

        render_sidebar_user_chip(
            user["full_name"],
            f"{user.get('student_id') or 'Student'} • {user.get('department') or 'Campus'}",
        )

        if st.button(
            "+ New Conversation", key="sb_new_chat", type="primary", use_container_width=True
        ):
            st.session_state["active_conversation_id"] = None
            st.session_state["nav_page"] = "AI Assistant"
            st.rerun()

        st.divider()

        current_page = st.session_state.get("nav_page", "AI Assistant")
        if current_page not in STUDENT_PAGES:
            current_page = "AI Assistant"

        selected = st.radio(
            "Navigation",
            STUDENT_PAGES,
            index=STUDENT_PAGES.index(current_page),
            label_visibility="collapsed",
        )
        if selected != current_page:
            st.session_state["nav_page"] = selected
            st.rerun()

        st.divider()
        st.markdown(
            "<div style='font-size:0.72rem; font-weight:600; text-transform:uppercase; "
            "letter-spacing:0.05em; color:#64748b; margin-bottom:0.35rem;'>Recent Chats</div>",
            unsafe_allow_html=True,
        )
        try:
            recent = client.list_conversations()[:6]
            if not recent:
                st.caption("No recent chats.")
            else:
                active_id = st.session_state.get("active_conversation_id")
                for conv in recent:
                    prefix = "› " if conv["id"] == active_id else ""
                    label = prefix + conv["title"][:26] + ("..." if len(conv["title"]) > 26 else "")
                    if st.button(label, key=f"sb_conv_{conv['id']}", use_container_width=True):
                        st.session_state["active_conversation_id"] = conv["id"]
                        st.session_state["nav_page"] = "AI Assistant"
                        st.rerun()
        except APIError:
            pass

        st.divider()
        if st.button("Sign Out", key="student_logout", use_container_width=True):
            for k in [
                "auth_token",
                "current_user",
                "nav_page",
                "active_conversation_id",
                "session_verified",
            ]:
                st.session_state.pop(k, None)
            st.rerun()

    page = st.session_state.get("nav_page", "AI Assistant")
    if page == "AI Assistant":
        _render_assistant_workspace(client, user)
    elif page == "Conversation History":
        _render_history(client)
    elif page == "Profile":
        _render_profile(client, user)
