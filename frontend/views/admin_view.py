"""Modern SaaS Administrator Portal: Overview, Document Management, User Management, Logs."""

import html

import pandas as pd
import streamlit as st

from frontend.api_client import APIError, BackendClient
from frontend.styles import (
    render_page_header,
    render_sidebar_user_chip,
    render_stat_card,
    render_status_badge,
)

ADMIN_PAGES = [
    "Overview & Analytics",
    "Document Management",
    "User Management",
    "System Logs",
]

CATEGORIES = [
    "Academic Regulations",
    "Admissions",
    "Examinations & Grading",
    "Tuition & Scholarships",
    "Campus Services",
    "Timetable & Calendar",
    "General",
]


def _render_overview(client: BackendClient) -> None:
    render_page_header(
        "Administrator Overview",
        "Monitor university documents, vector indexing health, and student usage.",
        badge_text="Online",
    )

    try:
        stats = client.get_admin_stats()
        health = client.health()
        docs = client.list_documents()
    except APIError as exc:
        st.error(f"Failed to load overview metrics: {exc}")
        return

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_stat_card(
            "Uploaded Documents",
            stats["total_documents"],
            f"Indexed: {stats['indexed_documents']} • Failed: {stats['failed_documents']}",
            icon="doc",
        )
    with c2:
        render_stat_card(
            "Document Chunks",
            stats["total_chunks"],
            f"ChromaDB vectors: {stats['vector_count']}",
            icon="layers",
        )
    with c3:
        render_stat_card(
            "Registered Users",
            stats["total_students"],
            f"Active students: {stats['active_students']}",
            icon="users",
        )
    with c4:
        render_stat_card(
            "AI Conversations",
            stats["total_conversations"],
            f"Total Q&A messages: {stats['total_messages']}",
            icon="chat",
        )

    rag_info = health.get("rag", {})
    db_info = health.get("database", {})

    col_left, col_right = st.columns([1.35, 1], gap="large")
    with col_left:
        st.subheader("Recent Document Uploads")
        if not docs:
            st.info("No documents uploaded yet. Open Document Management to add PDFs or TXT files.")
        else:
            for doc in docs[:5]:
                with st.container(border=True):
                    r1, r2 = st.columns([3.2, 1.4])
                    with r1:
                        st.markdown(f"**{doc['title']}**")
                        st.caption(
                            f"`{doc['filename']}` • {doc['page_count']} page(s) • "
                            f"{doc['chunk_count']} chunks • {doc['created_at'][:16].replace('T', ' ')}"
                        )
                    with r2:
                        st.markdown(
                            f"<div style='text-align:right;'>{render_status_badge(doc['category'])} "
                            f"{render_status_badge(doc['status'])}</div>",
                            unsafe_allow_html=True,
                        )

    with col_right:
        st.subheader("Coverage by Category")
        if docs:
            df = pd.DataFrame(docs)
            cat_summary = (
                df.groupby("category", as_index=False)
                .agg(Documents=("id", "count"), Chunks=("chunk_count", "sum"))
                .set_index("category")
            )
            st.bar_chart(cat_summary, color=["#0f172a", "#4f46e5"])
        else:
            st.caption("Upload documents to view category statistics.")

        st.subheader("System Stack")
        with st.container(border=True):
            db_badge = render_status_badge("Connected" if db_info.get("connected") else "Offline")
            gem_badge = render_status_badge(
                "Ready" if rag_info.get("gemini_configured") else "Key Missing"
            )
            st.markdown(
                f"""
                <p style="margin:0 0 0.5rem 0; font-size:0.86rem;">
                    <strong>Database (XAMPP):</strong> {html.escape(db_info.get('dialect', 'mysql').upper())} {db_badge}
                </p>
                <p style="margin:0 0 0.5rem 0; font-size:0.86rem;">
                    <strong>Embeddings:</strong> <code>{html.escape(rag_info.get('embedding_model', 'local'))}</code>
                </p>
                <p style="margin:0 0 0.5rem 0; font-size:0.86rem;">
                    <strong>Vector Store:</strong> ChromaDB ({rag_info.get('vector_count', 0)} vectors)
                </p>
                <p style="margin:0; font-size:0.86rem;">
                    <strong>Gemini LLM:</strong> <code>{html.escape(rag_info.get('gemini_model', 'gemini-3.5-flash-lite'))}</code> {gem_badge}
                </p>
                """,
                unsafe_allow_html=True,
            )


def _render_document_management(client: BackendClient) -> None:
    render_page_header(
        "Document Management",
        "Upload university PDF/TXT files, manage indexing status, and inspect extracted chunks.",
    )

    tab_library, tab_upload = st.tabs(["Documents Library", "Upload New Document"])

    with tab_upload:
        with st.container(border=True):
            st.markdown("#### Upload Official University Document")
            st.caption(
                "Supported formats: PDF (.pdf) and Plain Text (.txt). Text is automatically "
                "extracted with PyMuPDF, chunked, embedded, and stored in ChromaDB + MySQL."
            )
            u1, u2 = st.columns(2)
            with u1:
                title = st.text_input(
                    "Document Title *",
                    placeholder="e.g., Undergraduate Academic Regulations 2026",
                    key="upload_doc_title",
                )
            with u2:
                category = st.selectbox("Category *", CATEGORIES, key="upload_doc_cat")

            description = st.text_input(
                "Short Description (Optional)",
                placeholder="Brief summary of the handbook or policy...",
                key="upload_doc_desc",
            )
            uploaded_file = st.file_uploader(
                "Drag and drop a PDF or TXT file here, or click Browse files",
                type=["pdf", "txt"],
                accept_multiple_files=False,
                key="upload_doc_file",
            )

            if st.button(
                "Upload & Index Document",
                key="upload_doc_btn",
                type="primary",
                use_container_width=True,
            ):
                if not title.strip() or uploaded_file is None:
                    st.warning("Please enter a document title and select a `.pdf` or `.txt` file.")
                else:
                    try:
                        with st.spinner(
                            "Extracting text, generating embeddings, and indexing vectors..."
                        ):
                            doc = client.upload_document(
                                filename=uploaded_file.name,
                                file_bytes=uploaded_file.getvalue(),
                                content_type=uploaded_file.type or "application/octet-stream",
                                title=title.strip(),
                                category=category,
                                description=description.strip() or None,
                            )
                        if doc["status"] == "indexed":
                            st.success(
                                f"Indexed '{doc['title']}' — {doc['page_count']} page(s), "
                                f"{doc['chunk_count']} vector chunk(s)."
                            )
                        else:
                            st.error(
                                f"Upload saved, but indexing failed: {doc.get('error_message', 'Unknown error')}"
                            )
                    except APIError as exc:
                        st.error(f"Upload failed: {exc}")

    with tab_library:
        try:
            docs = client.list_documents()
        except APIError as exc:
            st.error(str(exc))
            return

        if not docs:
            st.info(
                "No documents uploaded yet. Switch to the 'Upload New Document' tab to add one."
            )
            return

        f1, f2, f3 = st.columns([2, 1.2, 1])
        with f1:
            search = st.text_input(
                "Search documents",
                placeholder="Filter by title or filename...",
                key="adm_doc_search",
            )
        with f2:
            cat_filter = st.selectbox(
                "Category",
                ["All"] + sorted({d["category"] for d in docs}),
                key="adm_doc_cat_filter",
            )
        with f3:
            status_filter = st.selectbox(
                "Status",
                ["All", "indexed", "failed", "processing", "pending"],
                key="adm_doc_status_filter",
            )

        filtered = [
            d
            for d in docs
            if (cat_filter == "All" or d["category"] == cat_filter)
            and (status_filter == "All" or d["status"] == status_filter)
            and (
                not search.strip()
                or search.lower() in d["title"].lower()
                or search.lower() in d["filename"].lower()
            )
        ]

        table_rows = [
            {
                "ID": d["id"],
                "Title": d["title"],
                "Category": d["category"],
                "Filename": d["filename"],
                "Format": d["file_type"].upper(),
                "Size (KB)": round(d["file_size"] / 1024, 1),
                "Pages": d["page_count"],
                "Chunks": d["chunk_count"],
                "Status": d["status"].upper(),
                "Uploaded": d["created_at"][:16].replace("T", " "),
            }
            for d in filtered
        ]
        st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)

        if not filtered:
            return

        st.markdown("##### Manage Selected Document")
        with st.container(border=True):
            doc_map = {f"#{d['id']} — {d['title']} ({d['status'].upper()})": d for d in filtered}
            selected_label = st.selectbox(
                "Select document", list(doc_map.keys()), label_visibility="collapsed"
            )
            selected_doc = doc_map[selected_label]

            info_col, act1, act2, act3 = st.columns([2.8, 1.1, 1.0, 1.0])
            with info_col:
                st.markdown(
                    f"{render_status_badge(selected_doc['category'])} "
                    f"{render_status_badge(selected_doc['status'])} "
                    f"<span style='color:#64748b; font-size:0.84rem; margin-left:0.4rem;'>"
                    f"<code>{html.escape(selected_doc['filename'])}</code> • "
                    f"{selected_doc['page_count']}p • {selected_doc['chunk_count']} chunks</span>",
                    unsafe_allow_html=True,
                )
            with act1:
                if st.button("Inspect Chunks", key="sel_inspect_btn", use_container_width=True):
                    st.session_state["inspect_doc_id"] = (
                        None
                        if st.session_state.get("inspect_doc_id") == selected_doc["id"]
                        else selected_doc["id"]
                    )
            with act2:
                if st.button("Re-index", key="sel_reindex_btn", use_container_width=True):
                    try:
                        with st.spinner("Re-indexing document..."):
                            client.reindex_document(selected_doc["id"])
                        st.success(f"Re-indexed '{selected_doc['title']}'.")
                        st.rerun()
                    except APIError as exc:
                        st.error(str(exc))
            with act3:
                if st.button("Delete", key="sel_delete_btn", use_container_width=True):
                    try:
                        client.delete_document(selected_doc["id"])
                        st.session_state.pop("inspect_doc_id", None)
                        st.success(f"Deleted '{selected_doc['title']}'.")
                        st.rerun()
                    except APIError as exc:
                        st.error(str(exc))

            if selected_doc.get("error_message"):
                st.error(f"Processing Error: {selected_doc['error_message']}")

            if st.session_state.get("inspect_doc_id") == selected_doc["id"]:
                try:
                    detail = client.get_document_detail(selected_doc["id"])
                    chunks = detail.get("chunks", [])
                    st.divider()
                    st.markdown(f"**Extracted Chunks ({len(chunks)})**")
                    for ch in chunks[:20]:
                        page_lbl = f"Page {ch['page_number']}" if ch.get("page_number") else "TXT"
                        st.caption(
                            f"Chunk #{ch['chunk_index']} • {page_lbl} • "
                            f"{ch['char_count']} chars • Vector `{ch['vector_id']}`"
                        )
                        st.text(ch["content"])
                    if len(chunks) > 20:
                        st.caption(f"Showing first 20 of {len(chunks)} chunks.")
                except APIError as exc:
                    st.error(str(exc))


def _render_user_management(client: BackendClient) -> None:
    render_page_header(
        "User Management",
        "View registered student accounts stored in MySQL and manage access.",
    )
    try:
        students = client.list_students()
    except APIError as exc:
        st.error(str(exc))
        return

    if not students:
        st.info("No students have registered yet.")
        return

    active_count = sum(1 for s in students if s["is_active"])
    k1, k2, k3 = st.columns(3)
    with k1:
        render_stat_card("Total Students", len(students), "Registered accounts", icon="users")
    with k2:
        render_stat_card("Active Accounts", active_count, "Authorized portal access", icon="users")
    with k3:
        render_stat_card(
            "Inactive Accounts", len(students) - active_count, "Access suspended", icon="users"
        )

    f1, f2 = st.columns([2.4, 1])
    with f1:
        search = st.text_input(
            "Search students",
            placeholder="Search by name, email, student ID, or department...",
            key="adm_stu_search",
        )
    with f2:
        status_opt = st.selectbox(
            "Account Status", ["All", "Active", "Inactive"], key="adm_stu_status"
        )

    filtered = [
        s
        for s in students
        if (
            status_opt == "All"
            or (status_opt == "Active" and s["is_active"])
            or (status_opt == "Inactive" and not s["is_active"])
        )
        and (
            not search.strip()
            or any(
                search.lower() in str(s.get(field) or "").lower()
                for field in ["full_name", "email", "student_id", "department"]
            )
        )
    ]

    user_rows = [
        {
            "ID": s["id"],
            "Student ID": s.get("student_id") or "N/A",
            "Full Name": s["full_name"],
            "Email": s["email"],
            "Department": s.get("department") or "—",
            "Semester": s.get("semester") or "—",
            "Status": "ACTIVE" if s["is_active"] else "INACTIVE",
            "Joined": s["created_at"][:10],
        }
        for s in filtered
    ]
    st.dataframe(pd.DataFrame(user_rows), use_container_width=True, hide_index=True)

    if filtered:
        st.markdown("##### Account Access Control")
        with st.container(border=True):
            stu_map = {
                f"{s['full_name']} ({s.get('student_id') or s['email']}) — {'ACTIVE' if s['is_active'] else 'INACTIVE'}": s
                for s in filtered
            }
            sel_stu_label = st.selectbox(
                "Select student", list(stu_map.keys()), label_visibility="collapsed"
            )
            sel_stu = stu_map[sel_stu_label]

            c1, c2 = st.columns([3.5, 1.3])
            with c1:
                badge = render_status_badge("Active" if sel_stu["is_active"] else "Inactive")
                st.markdown(
                    f"**{html.escape(sel_stu['full_name'])}** &nbsp; {badge}<br>"
                    f"<span style='color:#64748b; font-size:0.84rem;'>{html.escape(sel_stu['email'])} • "
                    f"{html.escape(sel_stu.get('department') or 'No department')}</span>",
                    unsafe_allow_html=True,
                )
            with c2:
                btn_label = "Deactivate Account" if sel_stu["is_active"] else "Activate Account"
                if st.button(
                    btn_label, key=f"toggle_sel_{sel_stu['id']}", use_container_width=True
                ):
                    try:
                        client.toggle_student_active(sel_stu["id"])
                        st.rerun()
                    except APIError as exc:
                        st.error(str(exc))


def _render_system_logs(client: BackendClient) -> None:
    render_page_header(
        "System Logs",
        "Inspect recent backend and RAG pipeline event logs.",
    )
    c1, c2 = st.columns([3, 1])
    with c1:
        line_count = st.slider("Tail lines", min_value=20, max_value=300, value=100, step=20)
    with c2:
        st.write("")
        st.button("Refresh Logs", use_container_width=True, type="primary")

    try:
        data = client.get_system_logs(lines=line_count)
        st.caption(f"Log file: `{data.get('log_file', '')}`")
        lines = data.get("lines", [])
        if not lines:
            st.info("Log file is currently empty.")
        else:
            st.code("\n".join(lines), language="log")
    except APIError as exc:
        st.error(str(exc))


def render_admin_portal(client: BackendClient, user: dict) -> None:
    """Render clean light SaaS sidebar and Administrator Portal workspace."""
    if user.get("role") != "admin":
        st.error("Access denied: Administrator privileges required.")
        return

    with st.sidebar:
        st.html(
            '<div style="display:flex; align-items:center; gap:0.55rem; margin-bottom:0.85rem;">'
            '<div style="width:30px; height:30px; border-radius:8px; background:#0f172a;'
            " display:flex; align-items:center; justify-content:center; color:#ffffff;"
            ' font-weight:800; font-size:0.75rem;">SU</div>'
            "<div>"
            '<div style="font-weight:700; font-size:0.94rem; color:#0f172a; line-height:1.1;">Smart University</div>'
            '<div style="font-size:0.72rem; color:#64748b;">Administrator Portal</div>'
            "</div></div>"
        )

        render_sidebar_user_chip(user["full_name"], "System Administrator")
        st.divider()

        current_page = st.session_state.get("nav_page", "Overview & Analytics")
        if current_page not in ADMIN_PAGES:
            current_page = "Overview & Analytics"

        selected = st.radio(
            "Admin Navigation",
            ADMIN_PAGES,
            index=ADMIN_PAGES.index(current_page),
            label_visibility="collapsed",
        )
        if selected != current_page:
            st.session_state["nav_page"] = selected
            st.rerun()

        st.divider()
        if st.button("Sign Out", key="admin_logout", use_container_width=True):
            for k in [
                "auth_token",
                "current_user",
                "nav_page",
                "inspect_doc_id",
                "session_verified",
            ]:
                st.session_state.pop(k, None)
            st.rerun()

    page = st.session_state.get("nav_page", "Overview & Analytics")
    if page == "Overview & Analytics":
        _render_overview(client)
    elif page == "Document Management":
        _render_document_management(client)
    elif page == "User Management":
        _render_user_management(client)
    elif page == "System Logs":
        _render_system_logs(client)
