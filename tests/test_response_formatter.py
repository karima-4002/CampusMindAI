"""Tests for AI response formatting, Markdown rendering, RTL support, and source separation."""

from pathlib import Path

from backend.services.document_processor import DocumentProcessor
from frontend.response_formatter import clean_source_snippet, format_ai_response
from frontend.styles import render_status_badge


def test_short_answer_formatting() -> None:
    """1. Short answer renders cleanly without raw Markdown or source clutter."""
    raw = "Minimum attendance is **75%** in all courses [Source 1]."
    res = format_ai_response(raw, has_sources=True)
    assert "<strong>75%</strong>" in res.html_body
    assert "[Source 1]" not in res.html_body
    assert "**" not in res.html_body
    assert res.is_rtl is False


def test_long_answer_with_headings_tables_and_code() -> None:
    """2. Long answer wrapped in accidental markdown fence renders H1/H2/H3, table, blockquote, code."""
    raw = """```markdown
# Règlement Académique
Voici le résumé officiel :
## Barème et Présence
### Conditions principales
> La présence minimale est obligatoire.

| Critère | Seuil |
|---|---|
| Présence | 75% |

Utilisez le code `SU-2026` lors de l'inscription.

```python
cgpa = 3.75
```
```"""
    res = format_ai_response(raw, has_sources=True)
    assert "<h1" in res.html_body
    assert "<h2" in res.html_body
    assert "<h3" in res.html_body
    assert "<blockquote" in res.html_body
    assert "<table>" in res.html_body
    assert "<code>SU-2026</code>" in res.html_body
    assert "<pre><code" in res.html_body
    assert "###" not in res.html_body
    assert "```markdown" not in res.html_body


def test_numbered_and_unicode_bullet_lists() -> None:
    """3. Numbered lists and unicode bullets normalize into proper <ol> and <ul> tags."""
    raw = (
        "Étapes d'inscription :\n"
        "1. Créer votre compte étudiant\n"
        "2. Vérifier votre email\n"
        "• Choisir les cours\n"
        "• Valider avant la semaine 2"
    )
    res = format_ai_response(raw, has_sources=False)
    assert "<ol>" in res.html_body
    assert "<ul>" in res.html_body
    assert '<li dir="auto">' in res.html_body
    assert "•" not in res.html_body


def test_source_metadata_separation() -> None:
    """4. Inline [Source N] and trailing Sources footer are separated when structured sources exist."""
    raw = (
        "Tuition can be paid in three installments [Source 1, Source 2].\n\n"
        "*[Source 1, Source 2: Tuition Fees, Installments & Scholarship Handbook, Page 2]*\n\n"
        "Sources:\n- [Source 1] scholarships_and_tuition_policy.pdf (Page 2)"
    )
    res = format_ai_response(raw, has_sources=True)
    assert "Tuition can be paid in three installments." in res.markdown_text
    assert "[Source 1" not in res.html_body
    assert "scholarships_and_tuition_policy.pdf" not in res.html_body


def test_french_answer_formatting() -> None:
    """5. French response preserves accents, headings, and lists cleanly."""
    raw = (
        "## Bourse d'excellence\n"
        "Les étudiants ayant une moyenne de **3,75** bénéficient d'une réduction de *50 %*."
    )
    res = format_ai_response(raw, has_sources=True)
    assert "Bourse d'excellence" in res.html_body
    assert "<strong>3,75</strong>" in res.html_body
    assert "<em>50 %</em>" in res.html_body
    assert res.is_rtl is False


def test_arabic_and_french_mixed_rtl() -> None:
    """6. Mixed French & Arabic sets dir='auto' per block and sets RTL when Arabic dominates."""
    mixed_rtl_dominant = (
        "### شروط المنحة الدراسية\n"
        "يجب على الطالب الحصول على معدل لا يقل عن **3.75** للتقديم على منحة التفوق.\n\n"
        "Pour plus de détails, consultez le **Manuel des Bourses**."
    )
    res_rtl = format_ai_response(mixed_rtl_dominant, has_sources=True)
    assert res_rtl.has_arabic is True
    assert res_rtl.is_rtl is True
    assert 'dir="auto"' in res_rtl.html_body
    assert "<strong>3.75</strong>" in res_rtl.html_body
    assert "<strong>Manuel des Bourses</strong>" in res_rtl.html_body

    mixed_french_dominant = (
        "### Bourse d'excellence\n"
        "Les étudiants doivent maintenir une moyenne minimale de **3.75**.\n\n"
        "شروط المنحة متوفرة في الدليل الرسمي."
    )
    res_ltr = format_ai_response(mixed_french_dominant, has_sources=False)
    assert res_ltr.has_arabic is True
    assert res_ltr.is_rtl is False
    assert '<p dir="auto">شروط المنحة متوفرة في الدليل الرسمي.</p>' in res_ltr.html_body


def test_no_relevant_document_refusal() -> None:
    """7. Refusal answer when no document matches renders clean danger badge and refusal text."""
    refusal = (
        "I could not find this information in the official university documents currently "
        "available in the knowledge base."
    )
    res = format_ai_response(refusal, has_sources=False)
    badge = render_status_badge("Information non disponible")
    assert "sua-badge-danger" in badge
    assert '<p dir="auto">' in res.html_body
    assert "I could not find this information" in res.html_body


def test_pdf_separator_cleanup_and_no_svg_or_iframe_in_frontend() -> None:
    """8. Ensure ====== PDF separators are stripped and frontend contains no <svg> or st.iframe."""
    raw_pdf = (
        "OFFICIAL HANDBOOK | Page 1\n"
        "==============================================================\n\n"
        "Attendance must be at least 75%."
    )
    cleaned_doc = DocumentProcessor._clean_text(raw_pdf)
    assert "====" not in cleaned_doc
    assert "Attendance must be at least 75%." in cleaned_doc

    cleaned_snip = clean_source_snippet("CAMPUS GUIDE\n================\nLibrary opens at 8:00 AM.")
    assert "====" not in cleaned_snip
    assert "Library opens at 8:00 AM." in cleaned_snip

    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
    for py_file in frontend_dir.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        assert "<svg" not in content.lower(), f"Found <svg in {py_file}"
        assert "st.iframe" not in content, f"Found st.iframe in {py_file}"
        assert "components.html" not in content, f"Found components.html in {py_file}"
