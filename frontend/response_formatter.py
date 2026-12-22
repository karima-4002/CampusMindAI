"""Response formatting, Markdown normalization, and RTL/mixed-language HTML rendering."""

import re
from dataclasses import dataclass

from markdown_it import MarkdownIt

_MD_RENDERER = (
    MarkdownIt("commonmark", {"html": False, "breaks": True, "linkify": False})
    .enable("table")
    .enable("strikethrough")
)

_ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
_LATIN_CHAR_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]")

_OUTER_FENCE_RE = re.compile(
    r"^\s*```(?:markdown|md|text)?\s*\n([\s\S]*?)\n```\s*$",
    re.IGNORECASE,
)
_INLINE_SOURCE_TAG_RE = re.compile(
    r"\s*(?:\*{1,2})?\[(?:Sources?|Références?)\s*\d+(?:\s*[,;]\s*(?:Sources?|Références?)?\s*\d+)*(?:\s*:[^\]]*)?\](?:\*{1,2})?",
    re.IGNORECASE,
)
_TRAILING_SOURCES_FOOTER_RE = re.compile(
    r"\n{1,2}(?:#{1,3}\s*)?(?:\*{1,2})?(?:Sources?(?:\s+utilisées)?|Références?)(?:\*{1,2})?\s*:\s*\n[\s\S]*$",
    re.IGNORECASE,
)


_DECORATIVE_LINE_RE = re.compile(r"^[ \t]*[=\-_*~]{3,}[ \t]*$")
_INLINE_SEPARATOR_RE = re.compile(r"[=\-_]{4,}")


def clean_source_snippet(raw_snippet: str) -> str:
    """Clean PDF extraction artifacts from a source snippet without changing its wording."""
    if not raw_snippet:
        return ""
    text = raw_snippet.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line for line in text.split("\n") if not _DECORATIVE_LINE_RE.match(line)]
    cleaned = "\n".join(lines)
    cleaned = _INLINE_SEPARATOR_RE.sub(" ", cleaned)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


@dataclass(frozen=True)
class FormattedResponse:
    """Cleaned Markdown, rendered safe HTML, and detected directionality."""

    markdown_text: str
    html_body: str
    is_rtl: bool
    has_arabic: bool


def detect_direction(text: str) -> tuple[bool, bool]:
    """Return (is_predominantly_rtl, contains_any_arabic)."""
    arabic_count = len(_ARABIC_CHAR_RE.findall(text))
    if arabic_count == 0:
        return False, False
    latin_count = len(_LATIN_CHAR_RE.findall(text))
    return arabic_count > latin_count, True


def clean_ai_markdown(raw_text: str, strip_source_tags: bool = True) -> str:
    """Normalize Gemini Markdown without altering answer meaning."""
    if not raw_text:
        return ""

    text = raw_text.replace("\r\n", "\n").replace("\r", "\n").strip()

    # Unwrap accidental ```markdown ... ``` outer fence around the whole answer
    fence_match = _OUTER_FENCE_RE.match(text)
    if fence_match:
        text = fence_match.group(1).strip()

    if strip_source_tags:
        text = _TRAILING_SOURCES_FOOTER_RE.sub("", text).strip()
        text = _INLINE_SOURCE_TAG_RE.sub("", text)
        # Clean stray spaces left before punctuation after removing [Source X]
        text = re.sub(r"[ \t]+([.,;:!?])", r"\1", text)

    lines = text.split("\n")
    normalized_lines: list[str] = []
    in_code_block = False

    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            normalized_lines.append(line)
            continue

        if in_code_block:
            normalized_lines.append(line)
            continue

        # Remove decorative PDF/TXT separator lines (======, ______, etc.) while keeping --- HR
        if _DECORATIVE_LINE_RE.match(line) and stripped != "---":
            continue
        line = _INLINE_SEPARATOR_RE.sub(" ", line)

        # Convert unicode bullets (•, ●, ▪) into standard Markdown list items
        bullet_match = re.match(r"^(\s*)[•●▪‣]\s+(.*)$", line)
        if bullet_match:
            line = f"{bullet_match.group(1)}- {bullet_match.group(2)}"
            stripped = line.lstrip()

        prev = normalized_lines[-1] if normalized_lines else ""
        prev_stripped = prev.strip()

        is_heading = bool(re.match(r"^#{1,6}\s+", stripped))
        is_list_item = bool(re.match(r"^(?:[-*+]|\d+[.)])\s+", stripped))
        is_blockquote = stripped.startswith(">")
        is_table_row = stripped.startswith("|") and "|" in stripped[1:]

        prev_is_list = bool(re.match(r"^(?:[-*+]|\d+[.)])\s+", prev.lstrip()))
        prev_is_table = prev.lstrip().startswith("|")
        prev_is_quote = prev.lstrip().startswith(">")

        # Ensure CommonMark blank lines before headings, new lists, blockquotes, and tables
        if prev_stripped:
            if is_heading:
                normalized_lines.append("")
            elif is_list_item and not prev_is_list:
                normalized_lines.append("")
            elif is_blockquote and not prev_is_quote:
                normalized_lines.append("")
            elif is_table_row and not prev_is_table:
                normalized_lines.append("")

        normalized_lines.append(line.rstrip())

    cleaned = "\n".join(normalized_lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def _inject_bidi_attributes(rendered_html: str) -> str:
    """Attach dir='auto' to block elements and prevent blank lines inside Streamlit HTML blocks."""
    html_out = re.sub(
        r"<(p|h1|h2|h3|h4|li|blockquote|th|td)>",
        r'<\1 dir="auto">',
        rendered_html,
    )
    # Prevent Streamlit's outer CommonMark parser from terminating HTML block on blank lines
    html_out = re.sub(r"\n{2,}", "\n", html_out)
    return html_out.strip()


def format_ai_response(raw_text: str, has_sources: bool = False) -> FormattedResponse:
    """Clean Markdown and convert to structured, RTL-aware HTML for the AI bubble."""
    cleaned_md = clean_ai_markdown(raw_text, strip_source_tags=has_sources)
    is_rtl, has_arabic = detect_direction(cleaned_md)
    raw_html = _MD_RENDERER.render(cleaned_md)
    bidi_html = _inject_bidi_attributes(raw_html)
    return FormattedResponse(
        markdown_text=cleaned_md,
        html_body=bidi_html,
        is_rtl=is_rtl,
        has_arabic=has_arabic,
    )
