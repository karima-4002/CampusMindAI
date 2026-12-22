"""Modern SaaS UI design system and components for Smart University Assistant."""

import html

import streamlit as st

from frontend.response_formatter import clean_source_snippet, format_ai_response

SAAS_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Noto+Sans+Arabic:wght@400;500;600;700&display=swap');

:root {
    --navy: #0f172a;
    --navy-mid: #1e293b;
    --indigo: #4f46e5;
    --indigo-hover: #4338ca;
    --indigo-soft: #eef2ff;
    --bg: #f8fafc;
    --surface: #ffffff;
    --border: #e2e8f0;
    --border-strong: #cbd5e1;
    --text: #0f172a;
    --muted: #64748b;
    --success-bg: #ecfdf5;
    --success-fg: #047857;
    --warn-bg: #fffbeb;
    --warn-fg: #b45309;
    --danger-bg: #fef2f2;
    --danger-fg: #b91c1c;
}

html, body, .stApp {
    font-family: 'Inter', 'Noto Sans Arabic', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
    background-color: var(--bg) !important;
    color: var(--text);
}

/* Clean top bar & responsive workspace width */
header[data-testid="stHeader"] {
    background-color: rgba(248, 250, 252, 0.9) !important;
    backdrop-filter: blur(8px);
}

#MainMenu, footer,
div[data-testid="stAppDeployButton"],
div[data-testid="stToolbarActions"] {
    display: none !important;
}

.stMainBlockContainer,
div[data-testid="stMainBlockContainer"] {
    padding-top: 3.75rem !important;
    padding-bottom: 3rem !important;
    max-width: 1160px !important;
}

h1, h2, h3, h4 {
    color: var(--navy);
    letter-spacing: -0.025em;
    font-weight: 700;
}

/* Crisp Light SaaS Sidebar (Linear / Claude style) */
section[data-testid="stSidebar"] {
    background-color: var(--surface) !important;
    border-right: 1px solid var(--border) !important;
}

section[data-testid="stSidebar"] hr {
    border-color: var(--border) !important;
    margin: 0.75rem 0 !important;
}

section[data-testid="stSidebar"] div[role="radiogroup"] > label {
    padding: 0.48rem 0.75rem !important;
    border-radius: 10px !important;
    margin-bottom: 0.15rem !important;
    font-size: 0.88rem !important;
    font-weight: 500 !important;
    color: var(--navy-mid) !important;
    transition: background-color 0.15s ease, color 0.15s ease;
}

section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {
    background-color: #f1f5f9 !important;
}

section[data-testid="stSidebar"] div[role="radiogroup"] > label[data-checked="true"],
section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {
    background-color: var(--indigo-soft) !important;
    color: var(--indigo) !important;
    font-weight: 600 !important;
}

section[data-testid="stSidebar"] .stButton > button {
    border-radius: 10px !important;
    font-size: 0.84rem !important;
    font-weight: 500 !important;
    justify-content: flex-start !important;
    text-align: left !important;
    border: 1px solid transparent !important;
    background-color: transparent !important;
    color: #334155 !important;
    padding: 0.42rem 0.7rem !important;
    transition: all 0.15s ease;
}

section[data-testid="stSidebar"] .stButton > button:hover {
    background-color: #f1f5f9 !important;
    color: var(--navy) !important;
}

section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background-color: var(--navy) !important;
    color: #ffffff !important;
    justify-content: center !important;
    text-align: center !important;
    font-weight: 600 !important;
    padding: 0.55rem 0.9rem !important;
    border: 1px solid var(--navy) !important;
}

section[data-testid="stSidebar"] .stButton > button[kind="primary"]:hover {
    background-color: var(--indigo) !important;
    border-color: var(--indigo) !important;
}

/* Global Buttons */
.stButton > button {
    border-radius: 10px !important;
    font-weight: 500 !important;
    font-size: 0.88rem !important;
    transition: all 0.16s ease !important;
}

.stButton > button[kind="primary"] {
    background-color: var(--navy) !important;
    border: 1px solid var(--navy) !important;
    color: #ffffff !important;
}

.stButton > button[kind="primary"]:hover {
    background-color: var(--indigo) !important;
    border-color: var(--indigo) !important;
    box-shadow: 0 4px 14px rgba(79, 70, 229, 0.22) !important;
}

.stButton > button[kind="secondary"] {
    background-color: var(--surface) !important;
    border: 1px solid var(--border) !important;
    color: var(--navy) !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03) !important;
}

.stButton > button[kind="secondary"]:hover {
    border-color: var(--indigo) !important;
    background-color: #fafbff !important;
    color: var(--indigo) !important;
}

/* Containers with border=True -> elevated white SaaS cards */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: var(--surface) !important;
    border: 1px solid var(--border) !important;
    border-radius: 14px !important;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 4px 12px rgba(15, 23, 42, 0.02) !important;
}

/* Clean Inputs */
div[data-baseweb="input"] > div,
div[data-baseweb="textarea"] > div,
div[data-baseweb="select"] > div {
    border-radius: 10px !important;
    border: 1px solid var(--border) !important;
    background-color: #ffffff !important;
}

div[data-baseweb="input"] > div:focus-within,
div[data-baseweb="textarea"] > div:focus-within {
    border-color: var(--indigo) !important;
    box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.12) !important;
}

/* File Uploader Dropzone */
section[data-testid="stFileUploaderDropzone"] {
    background-color: #fafbff !important;
    border: 1.5px dashed #a5b4fc !important;
    border-radius: 14px !important;
    padding: 1.75rem 1.25rem !important;
    transition: all 0.18s ease;
}

section[data-testid="stFileUploaderDropzone"]:hover {
    border-color: var(--indigo) !important;
    background-color: var(--indigo-soft) !important;
}

/* Tabs */
div[data-baseweb="tab-list"] {
    gap: 0.4rem;
    border-bottom: 1px solid var(--border);
}

button[data-baseweb="tab"] {
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    color: var(--muted) !important;
    padding: 0.55rem 0.9rem !important;
}

button[data-baseweb="tab"][aria-selected="true"] {
    color: var(--indigo) !important;
}

/* Chat Messages & Bottom Input */
div[data-testid="stChatInput"] {
    border-radius: 14px !important;
    border: 1px solid var(--border-strong) !important;
    box-shadow: 0 4px 18px rgba(15, 23, 42, 0.06) !important;
    background-color: #ffffff !important;
}

/* Dedicated User & AI Chat Bubbles */
.sua-user-row {
    display: flex;
    justify-content: flex-end;
    margin: 0.75rem 0 0.55rem 0;
}

.sua-user-bubble {
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
    color: #f8fafc;
    border-radius: 16px 16px 4px 16px;
    padding: 0.85rem 1.15rem;
    max-width: min(76%, 640px);
    font-size: 15px;
    line-height: 1.62;
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.12);
    overflow-wrap: anywhere;
    word-break: normal;
}

.sua-ai-row {
    display: flex;
    justify-content: flex-start;
    margin: 0.45rem 0 0.45rem 0;
}

.sua-ai-bubble {
    background: #ffffff;
    border: 1px solid var(--border);
    border-radius: 6px 16px 16px 16px;
    padding: 1.15rem 1.4rem;
    width: 100%;
    max-width: 820px;
    box-shadow: 0 2px 12px rgba(15, 23, 42, 0.04);
    overflow-wrap: anywhere;
}

.sua-ai-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.5rem;
    padding-bottom: 0.7rem;
    margin-bottom: 0.85rem;
    border-bottom: 1px solid #f1f5f9;
}

.sua-ai-identity {
    display: inline-flex;
    align-items: center;
    gap: 0.55rem;
}

.sua-ai-avatar {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    background: linear-gradient(135deg, #0f172a 0%, #4f46e5 100%);
    color: #ffffff;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

.sua-ai-name {
    font-weight: 600;
    font-size: 0.86rem;
    color: var(--navy);
}

.sua-ai-meta {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    font-size: 0.74rem;
    color: var(--muted);
}

.sua-ai-body {
    font-size: 15.5px;
    line-height: 1.72;
    color: #1e293b;
    max-width: 72ch;
    overflow-wrap: anywhere;
    word-break: normal;
}

.sua-ai-body.sua-rtl {
    direction: rtl;
    text-align: right;
    max-width: 100%;
}

.sua-ai-body p {
    margin: 0 0 0.82rem 0;
}

.sua-ai-body p:last-child {
    margin-bottom: 0;
}

.sua-ai-body h1 {
    font-size: 1.24rem;
    font-weight: 700;
    color: var(--navy);
    margin: 1.15rem 0 0.5rem 0;
    padding-bottom: 0.3rem;
    border-bottom: 1px solid #e2e8f0;
}

.sua-ai-body h2 {
    font-size: 1.08rem;
    font-weight: 700;
    color: var(--navy);
    margin: 1.05rem 0 0.42rem 0;
}

.sua-ai-body h3, .sua-ai-body h4 {
    font-size: 0.98rem;
    font-weight: 700;
    color: #1e293b;
    margin: 0.9rem 0 0.35rem 0;
}

.sua-ai-body h1:first-child,
.sua-ai-body h2:first-child,
.sua-ai-body h3:first-child {
    margin-top: 0;
}

.sua-ai-body ul, .sua-ai-body ol {
    margin: 0.35rem 0 0.9rem 0;
    padding-inline-start: 1.5rem;
}

.sua-ai-body li {
    margin-bottom: 0.38rem;
    line-height: 1.68;
}

.sua-ai-body li > p {
    margin: 0.2rem 0;
}

.sua-ai-body strong {
    color: var(--navy);
    font-weight: 650;
}

.sua-ai-body blockquote {
    margin: 0.75rem 0;
    padding: 0.65rem 1rem;
    border-inline-start: 3px solid var(--indigo);
    background: #f8fafc;
    border-radius: 0 10px 10px 0;
    color: #334155;
}

.sua-ai-body.sua-rtl blockquote {
    border-radius: 10px 0 0 10px;
}

.sua-ai-body table {
    width: 100%;
    border-collapse: collapse;
    margin: 0.85rem 0;
    font-size: 0.9rem;
    display: block;
    overflow-x: auto;
}

.sua-ai-body th, .sua-ai-body td {
    border: 1px solid var(--border);
    padding: 0.55rem 0.8rem;
    text-align: start;
}

.sua-ai-body th {
    background: #f1f5f9;
    font-weight: 600;
    color: var(--navy);
}

.sua-ai-body code {
    background: #f1f5f9;
    color: #312e81;
    padding: 0.12rem 0.38rem;
    border-radius: 6px;
    font-size: 0.86em;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}

.sua-ai-body pre {
    background: #0f172a;
    color: #e2e8f0;
    padding: 0.9rem 1.05rem;
    border-radius: 10px;
    overflow-x: auto;
    margin: 0.75rem 0;
    direction: ltr;
    text-align: left;
}

.sua-ai-body pre code {
    background: transparent;
    color: inherit;
    padding: 0;
    font-size: 0.84rem;
    line-height: 1.55;
}

/* Sources utilisées section separation & cards */
.sua-sources-divider {
    max-width: 820px;
    margin: 0.95rem 0 0.45rem 0;
    padding-top: 0.65rem;
    border-top: 1px solid #e2e8f0;
    font-size: 0.73rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #64748b;
}

.sua-chat-stream div[data-testid="stExpander"] {
    max-width: 820px;
    border: 1px solid var(--border) !important;
    border-radius: 12px !important;
    background-color: #ffffff !important;
    margin: 0.2rem 0 1.25rem 0 !important;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04) !important;
}

.sua-source-card {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-left: 3px solid var(--indigo);
    border-radius: 10px;
    padding: 0.9rem 1.05rem;
    margin: 0.55rem 0;
}

.sua-source-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-bottom: 0.5rem;
}

.sua-source-title {
    font-weight: 650;
    font-size: 0.9rem;
    color: var(--navy);
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
}

.sua-source-index {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 22px;
    height: 22px;
    padding: 0 0.35rem;
    border-radius: 6px;
    background: var(--indigo-soft);
    color: var(--indigo);
    font-size: 0.74rem;
    font-weight: 700;
}

.sua-source-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
    font-size: 0.76rem;
    color: var(--muted);
}

.sua-source-snippet {
    font-size: 0.87rem;
    color: #334155;
    line-height: 1.65;
    padding-top: 0.45rem;
    border-top: 1px dashed #e2e8f0;
    overflow-wrap: anywhere;
}

/* Prompt Suggestion Cards: style secondary buttons inside .sua-prompt-grid */
.sua-prompt-wrap div[data-testid="stButton"] > button {
    min-height: 76px !important;
    padding: 0.85rem 1rem !important;
    text-align: left !important;
    justify-content: flex-start !important;
    align-items: flex-start !important;
    white-space: normal !important;
    line-height: 1.45 !important;
    border-radius: 12px !important;
    background-color: #ffffff !important;
    border: 1px solid var(--border) !important;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04) !important;
}

.sua-prompt-wrap div[data-testid="stButton"] > button:hover {
    border-color: var(--indigo) !important;
    background-color: #fafbff !important;
    transform: translateY(-1px);
    box-shadow: 0 6px 16px rgba(79, 70, 229, 0.08) !important;
}

/* Custom SaaS Components */
.sua-page-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.75rem;
    padding-bottom: 0.9rem;
    margin-bottom: 1.15rem;
    border-bottom: 1px solid var(--border);
}

.sua-page-title {
    margin: 0;
    font-size: 1.4rem;
    font-weight: 700;
    color: var(--navy);
    line-height: 1.2;
}

.sua-page-sub {
    margin: 0.25rem 0 0 0;
    font-size: 0.88rem;
    color: var(--muted);
}

.sua-stat-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.05rem 1.2rem;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
    margin-bottom: 0.75rem;
}

.sua-stat-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.4rem;
}

.sua-stat-label {
    font-size: 0.74rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
}

.sua-stat-icon {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    background: var(--indigo-soft);
    color: var(--indigo);
    display: flex;
    align-items: center;
    justify-content: center;
}

.sua-stat-value {
    font-size: 1.65rem;
    font-weight: 800;
    color: var(--navy);
    line-height: 1.15;
}

.sua-stat-sub {
    font-size: 0.77rem;
    color: var(--muted);
    margin-top: 0.25rem;
}

.sua-badge {
    display: inline-flex;
    align-items: center;
    padding: 0.16rem 0.58rem;
    border-radius: 9999px;
    font-size: 0.72rem;
    font-weight: 600;
    white-space: nowrap;
}

.sua-badge-ok {
    background: var(--success-bg);
    color: var(--success-fg);
    border: 1px solid #a7f3d0;
}

.sua-badge-danger {
    background: var(--danger-bg);
    color: var(--danger-fg);
    border: 1px solid #fecaca;
}

.sua-badge-warn {
    background: var(--warn-bg);
    color: var(--warn-fg);
    border: 1px solid #fde68a;
}

.sua-badge-info {
    background: var(--indigo-soft);
    color: var(--indigo);
    border: 1px solid #c7d2fe;
}

.sua-source-card {
    background: #f8fafc;
    border: 1px solid var(--border);
    border-left: 3px solid var(--indigo);
    border-radius: 10px;
    padding: 0.75rem 0.95rem;
    margin: 0.45rem 0;
}

.sua-source-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.4rem;
    margin-bottom: 0.35rem;
}

.sua-source-title {
    font-weight: 600;
    font-size: 0.86rem;
    color: var(--navy);
}

.sua-source-meta {
    font-size: 0.76rem;
    color: var(--muted);
}

.sua-source-snippet {
    font-size: 0.82rem;
    color: #334155;
    line-height: 1.5;
}

.sua-empty-hero {
    text-align: center;
    padding: 2rem 1rem 1.25rem 1rem;
}

.sua-empty-emblem {
    width: 48px;
    height: 48px;
    border-radius: 14px;
    background: linear-gradient(135deg, #0f172a 0%, #4f46e5 100%);
    color: #ffffff;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 0.85rem;
    box-shadow: 0 8px 20px rgba(79, 70, 229, 0.18);
}

.sua-empty-hero h2 {
    margin: 0 0 0.4rem 0;
    font-size: 1.45rem;
    font-weight: 700;
}

.sua-empty-hero p {
    margin: 0 auto;
    max-width: 540px;
    color: var(--muted);
    font-size: 0.92rem;
    line-height: 1.55;
}

.sua-thinking {
    display: inline-flex;
    align-items: center;
    gap: 0.55rem;
    color: var(--indigo);
    font-size: 0.88rem;
    font-weight: 500;
}

.sua-dots span {
    display: inline-block;
    width: 7px;
    height: 7px;
    margin-right: 3px;
    background-color: var(--indigo);
    border-radius: 50%;
    animation: suaPulse 1.3s infinite ease-in-out both;
}

.sua-dots span:nth-child(1) { animation-delay: -0.32s; }
.sua-dots span:nth-child(2) { animation-delay: -0.16s; }

@keyframes suaPulse {
    0%, 80%, 100% { transform: scale(0.5); opacity: 0.35; }
    40% { transform: scale(1); opacity: 1; }
}

.sua-user-chip {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    background: #f8fafc;
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 0.65rem 0.75rem;
    margin-bottom: 0.75rem;
}

.sua-avatar {
    width: 34px;
    height: 34px;
    border-radius: 9px;
    background: linear-gradient(135deg, #0f172a 0%, #4f46e5 100%);
    color: #ffffff;
    font-weight: 700;
    font-size: 0.82rem;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

@media (max-width: 768px) {
    .stMainBlockContainer,
    div[data-testid="stMainBlockContainer"] {
        padding-left: 0.85rem !important;
        padding-right: 0.85rem !important;
        padding-top: 3.5rem !important;
    }
    .sua-page-title {
        font-size: 1.18rem;
    }
    .sua-user-bubble {
        max-width: 92%;
        font-size: 14.5px;
    }
    .sua-ai-bubble {
        padding: 0.95rem 1.05rem;
    }
    .sua-ai-body {
        font-size: 15px;
        line-height: 1.65;
    }
}
</style>
"""


# Clean CSS emblem glyphs (monograms & typographic markers)
UI_GLYPHS = {
    "cap": "SU",
    "sparkles": "✦",
    "doc": "DOC",
    "users": "USR",
    "layers": "RAG",
    "chat": "AI",
}


def inject_styles() -> None:
    """Inject global SaaS CSS into Streamlit."""
    st.markdown(SAAS_CSS, unsafe_allow_html=True)


def render_page_header(title: str, subtitle: str, badge_text: str = "") -> None:
    """Render a clean, minimal SaaS page header."""
    badge_html = render_status_badge(badge_text) if badge_text else ""
    st.html(
        f'<div class="sua-page-head">'
        f'<div><h1 class="sua-page-title">{html.escape(title)}</h1>'
        f'<p class="sua-page-sub">{html.escape(subtitle)}</p></div>'
        f"<div>{badge_html}</div>"
        f"</div>"
    )


def render_stat_card(
    label: str, value: str | int, subtitle: str = "", icon: str = "layers"
) -> None:
    """Render a clean KPI card with a typographic CSS badge."""
    sub_html = f'<div class="sua-stat-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    glyph = UI_GLYPHS.get(icon, "RAG")
    st.html(
        f'<div class="sua-stat-card">'
        f'<div class="sua-stat-head">'
        f'<div class="sua-stat-label">{html.escape(label)}</div>'
        f'<div class="sua-stat-icon" style="font-size:0.65rem; font-weight:700;">{glyph}</div>'
        f"</div>"
        f'<div class="sua-stat-value">{html.escape(str(value))}</div>'
        f"{sub_html}"
        f"</div>"
    )


def render_status_badge(status_text: str) -> str:
    """Return HTML pill badge for statuses."""
    norm = status_text.lower()
    if norm in {
        "indexed",
        "grounded",
        "active",
        "ok",
        "online",
        "ready",
        "connected",
        "verified",
        "vérifié",
    }:
        cls = "sua-badge-ok"
    elif norm in {
        "failed",
        "inactive",
        "refusal",
        "offline",
        "not available",
        "information non disponible",
    }:
        cls = "sua-badge-danger"
    elif norm in {"processing", "pending", "key missing"}:
        cls = "sua-badge-warn"
    else:
        cls = "sua-badge-info"
    return f'<span class="sua-badge {cls}">{html.escape(status_text)}</span>'


def render_source_card(source: dict, index: int) -> None:
    """Render a clean grounded document citation card without raw SVG or PDF artifacts."""
    title = html.escape(str(source.get("document_title", "Official Document")))
    filename = html.escape(str(source.get("filename", "")))
    category = html.escape(str(source.get("category", "General")))
    page_num = source.get("page_number")
    page_str = f"Page {page_num}" if page_num else "Document TXT"
    score = float(source.get("score", 0.0))
    cleaned_snippet = clean_source_snippet(str(source.get("snippet", "")))
    snippet = html.escape(cleaned_snippet).replace("\n", "<br>")

    st.html(
        f'<div class="sua-source-card">'
        f'<div class="sua-source-header">'
        f'<div class="sua-source-title">'
        f'<span class="sua-source-index">{index}</span>'
        f"<span>{title}</span>"
        f"</div>"
        f'<div class="sua-source-meta">'
        f'<span class="sua-badge sua-badge-info">{category}</span>'
        f"<code>{filename}</code>"
        f"<span>&middot;</span><strong>{page_str}</strong>"
        f"<span>&middot;</span><span>Pertinence : <strong>{score:.0%}</strong></span>"
        f"</div>"
        f"</div>"
        f'<div class="sua-source-snippet" dir="auto">{snippet}</div>'
        f"</div>"
    )


def render_user_message(content: str) -> None:
    """Render a distinct right-aligned user chat bubble with auto bidi direction."""
    safe_text = html.escape(content).replace("\n", "<br>")
    st.html(
        f'<div class="sua-user-row">'
        f'<div class="sua-user-bubble" dir="auto">{safe_text}</div>'
        f"</div>"
    )


def render_ai_message(
    content: str,
    grounded: bool = True,
    model_used: str | None = None,
    sources: list[dict] | None = None,
    expand_sources: bool = False,
) -> None:
    """Render a structured, Markdown-formatted, RTL-aware AI bubble + separate Sources utilisées."""
    has_sources = bool(sources)
    formatted = format_ai_response(content, has_sources=has_sources)

    badge_html = render_status_badge("Vérifié" if grounded else "Information non disponible")
    model_label = html.escape(str(model_used or "RAG Gate"))
    rtl_cls = " sua-rtl" if formatted.is_rtl else ""
    dir_attr = ' dir="rtl"' if formatted.is_rtl else ""

    st.html(
        '<div class="sua-ai-row">'
        '<div class="sua-ai-bubble">'
        '<div class="sua-ai-header">'
        '<div class="sua-ai-identity">'
        '<div class="sua-ai-avatar" style="font-size:0.85rem; font-weight:700;">✦</div>'
        '<span class="sua-ai-name">Smart University AI</span>'
        "</div>"
        f'<div class="sua-ai-meta">{badge_html}<span>{model_label}</span></div>'
        "</div>"
        f'<div class="sua-ai-body{rtl_cls}"{dir_attr}>{formatted.html_body}</div>'
        "</div>"
        "</div>"
    )

    if sources:
        st.html(
            f'<div class="sua-sources-divider">'
            f"Sources utilisées &middot; {len(sources)} source(s) pertinente(s)"
            f"</div>"
        )
        for idx, src in enumerate(sources, start=1):
            src_title = str(src.get("document_title", "Document officiel"))
            page_num = src.get("page_number")
            page_lbl = f"Page {page_num}" if page_num else "TXT"
            score = float(src.get("score", 0.0))
            with st.expander(
                f"[{idx}] {src_title} — {page_lbl} ({score:.0%})",
                expanded=bool(expand_sources and idx == 1),
                icon=":material/description:",
            ):
                render_source_card(src, idx)


def render_thinking_indicator(label: str = "Recherche dans les documents officiels...") -> str:
    """Return HTML animated thinking indicator."""
    return (
        f'<div class="sua-thinking">'
        f'<div class="sua-dots"><span></span><span></span><span></span></div>'
        f"<span>{html.escape(label)}</span>"
        f"</div>"
    )


def render_sidebar_user_chip(full_name: str, subtitle: str) -> None:
    """Render clean light sidebar user profile chip."""
    parts = [p for p in full_name.strip().split() if p]
    initials = "".join(p[0].upper() for p in parts[:2]) or "U"
    st.html(
        f'<div class="sua-user-chip">'
        f'<div class="sua-avatar">{html.escape(initials)}</div>'
        f'<div style="overflow:hidden;">'
        f'<div style="font-weight:600; font-size:0.86rem; color:#0f172a; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">'
        f"{html.escape(full_name)}</div>"
        f'<div style="font-size:0.74rem; color:#64748b; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">'
        f"{html.escape(subtitle)}</div>"
        f"</div></div>"
    )
