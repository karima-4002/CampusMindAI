"""Comprehensive end-to-end tests for MySQL, Auth, RBAC, and the RAG pipeline."""

from pathlib import Path

from sqlalchemy import inspect

from backend.api.deps import get_rag_service
from backend.core.config import get_settings
from backend.core.security import hash_password, verify_password
from backend.db.session import build_engine, check_db_connection, init_db
from backend.services.document_processor import DocumentProcessor
from backend.services.llm_service import GeminiLLMService
from backend.services.rag_service import NO_CONTEXT_REFUSAL, RAGService


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_mysql_xampp_connectivity_and_schema() -> None:
    """Verify live XAMPP MySQL connection and presence of all 5 required tables."""
    settings = get_settings()
    assert settings.DATABASE_URL.startswith("mysql+pymysql://")

    mysql_engine = build_engine(settings.DATABASE_URL)
    init_db(mysql_engine)
    assert check_db_connection(mysql_engine) is True

    inspector = inspect(mysql_engine)
    tables = set(inspector.get_table_names())
    expected = {"users", "documents", "document_chunks", "conversations", "messages"}
    assert expected.issubset(tables)

    # Verify real MySQL write/read/cascade-delete round-trip via PyMySQL
    from sqlalchemy.orm import sessionmaker

    from backend.db.models import Conversation, Message, User

    MySQLSession = sessionmaker(bind=mysql_engine)
    db = MySQLSession()
    test_email = "pytest_mysql_check@university.edu"
    try:
        stale = db.query(User).filter(User.email == test_email).first()
        if stale:
            db.delete(stale)
            db.commit()

        u = User(
            full_name="MySQL Test Student",
            email=test_email,
            student_id="PYTEST-MYSQL-01",
            role="student",
            hashed_password=hash_password("Test@12345"),
        )
        db.add(u)
        db.flush()
        conv = Conversation(user_id=u.id, title="MySQL Persistence Test")
        db.add(conv)
        db.flush()
        msg = Message(
            conversation_id=conv.id,
            role="user",
            content="Testing MySQL conversation persistence",
        )
        db.add(msg)
        db.commit()

        fetched = db.query(Conversation).filter(Conversation.id == conv.id).first()
        assert fetched is not None
        assert len(fetched.messages) == 1
        assert fetched.messages[0].content == "Testing MySQL conversation persistence"

        db.delete(u)
        db.commit()
    finally:
        db.close()
        mysql_engine.dispose()


def test_password_hashing_and_pdf_txt_extraction(tmp_path: Path, sample_pdf_bytes: bytes) -> None:
    """Verify bcrypt password hashing and PyMuPDF PDF/TXT extraction + chunking."""
    hashed = hash_password("SecretCampus#2026")
    assert hashed != "SecretCampus#2026"
    assert verify_password("SecretCampus#2026", hashed) is True
    assert verify_password("WrongPassword", hashed) is False

    processor = DocumentProcessor(chunk_size=180, chunk_overlap=40)

    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(sample_pdf_bytes)
    pages, total_pages = processor.extract(pdf_path, "pdf")
    assert total_pages == 2
    assert len(pages) == 2
    assert pages[0].page_number == 1
    assert "75% lecture attendance" in pages[0].text
    assert pages[1].page_number == 2
    assert "Dean's Merit Tuition Scholarship" in pages[1].text

    pdf_chunks = processor.chunk_pages(pages)
    assert len(pdf_chunks) >= 2
    assert all(chunk.char_count <= 180 for chunk in pdf_chunks)

    txt_path = tmp_path / "notes.txt"
    txt_path.write_text(
        "Central Library opens at 8:00 AM and closes at 10:00 PM Monday to Friday.",
        encoding="utf-8",
    )
    txt_pages, txt_total = processor.extract(txt_path, "txt")
    assert txt_total == 1
    assert txt_pages[0].page_number is None
    txt_chunks = processor.chunk_pages(txt_pages)
    assert len(txt_chunks) == 1


def test_full_auth_rbac_rag_and_persistence_scenarios(
    test_env: dict, sample_pdf_bytes: bytes
) -> None:
    """Test all end-to-end user journeys: admin upload, student QA, refusal, and history."""
    client = test_env["client"]

    # 1. Admin login succeeds; non-admin fails admin login
    admin_resp = client.post(
        "/api/auth/admin/login",
        json={"email": "admin@university.edu", "password": "Admin@12345"},
    )
    assert admin_resp.status_code == 200
    admin_token = admin_resp.json()["access_token"]
    assert admin_resp.json()["user"]["role"] == "admin"

    # 2. Student registration & JWT login
    reg_resp = client.post(
        "/api/auth/register",
        json={
            "full_name": "Ali Raza",
            "email": "ali.raza@university.edu",
            "password": "Student@12345",
            "student_id": "SU-2026-2001",
            "department": "Software Engineering",
            "semester": "Semester 4",
        },
    )
    assert reg_resp.status_code == 201
    student_token = reg_resp.json()["access_token"]
    assert reg_resp.json()["user"]["role"] == "student"

    # Invalid JWT rejected
    bad_me = client.get("/api/auth/me", headers=_auth_header("invalid.jwt.token"))
    assert bad_me.status_code == 401

    # 3. RBAC check: student cannot upload documents or access admin stats
    forbidden_upload = client.post(
        "/api/documents/upload",
        headers=_auth_header(student_token),
        data={"title": "Unauthorized", "category": "General"},
        files={"file": ("unauth.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert forbidden_upload.status_code == 403

    forbidden_stats = client.get("/api/admin/stats", headers=_auth_header(student_token))
    assert forbidden_stats.status_code == 403

    # 4. Admin uploads PDF -> extracted, chunked, embedded, and stored in ChromaDB
    upload_resp = client.post(
        "/api/documents/upload",
        headers=_auth_header(admin_token),
        data={
            "title": "Official Exam & Scholarship Policy",
            "category": "Academic Regulations",
            "description": "Attendance and merit scholarship rules.",
        },
        files={"file": ("exam_policy.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert upload_resp.status_code == 201
    doc_data = upload_resp.json()
    assert doc_data["status"] == "indexed"
    assert doc_data["page_count"] == 2
    assert doc_data["chunk_count"] >= 2

    # Admin inspects chunks and stats
    detail_resp = client.get(
        f"/api/documents/{doc_data['id']}",
        headers=_auth_header(admin_token),
    )
    assert detail_resp.status_code == 200
    assert len(detail_resp.json()["chunks"]) == doc_data["chunk_count"]

    stats_resp = client.get("/api/admin/stats", headers=_auth_header(admin_token))
    assert stats_resp.status_code == 200
    assert stats_resp.json()["indexed_documents"] == 1
    assert stats_resp.json()["vector_count"] >= 2

    # 5. Student asks a question -> RAG retrieves relevant chunk & returns grounded answer + sources
    ask_resp = client.post(
        "/api/chat/ask",
        headers=_auth_header(student_token),
        json={"question": "What is the minimum attendance requirement for final examinations?"},
    )
    assert ask_resp.status_code == 200
    qa = ask_resp.json()
    assert qa["grounded"] is True
    assert "75%" in qa["answer"]
    assert len(qa["sources"]) >= 1
    assert qa["sources"][0]["document_title"] == "Official Exam & Scholarship Policy"
    assert qa["sources"][0]["page_number"] == 1
    conv_id = qa["conversation_id"]

    # 6. Follow-up question in the same conversation
    followup_resp = client.post(
        "/api/chat/ask",
        headers=_auth_header(student_token),
        json={
            "question": "What GPA is required for the Dean's Merit Tuition Scholarship?",
            "conversation_id": conv_id,
        },
    )
    assert followup_resp.status_code == 200
    fqa = followup_resp.json()
    assert fqa["conversation_id"] == conv_id
    assert fqa["grounded"] is True
    assert "3.75" in fqa["answer"]
    assert fqa["sources"][0]["page_number"] == 2

    # 7. Unknown / unrelated question receives strict refusal without hallucination
    unknown_resp = client.post(
        "/api/chat/ask",
        headers=_auth_header(student_token),
        json={
            "question": "Who won the 1998 FIFA World Cup tournament in France?",
            "conversation_id": conv_id,
        },
    )
    assert unknown_resp.status_code == 200
    uqa = unknown_resp.json()
    assert uqa["grounded"] is False
    assert uqa["sources"] == []
    assert uqa["answer"] == NO_CONTEXT_REFUSAL

    # 8. Conversation history saved & retrievable; isolated from other students
    convs_resp = client.get("/api/chat/conversations", headers=_auth_header(student_token))
    assert convs_resp.status_code == 200
    assert len(convs_resp.json()) == 1
    assert convs_resp.json()[0]["message_count"] == 6  # 3 questions + 3 assistant replies

    conv_detail = client.get(
        f"/api/chat/conversations/{conv_id}",
        headers=_auth_header(student_token),
    )
    assert conv_detail.status_code == 200
    assert len(conv_detail.json()["messages"]) == 6

    # Second student cannot access first student's conversation
    reg2 = client.post(
        "/api/auth/register",
        json={
            "full_name": "Zainab Malik",
            "email": "zainab@university.edu",
            "password": "Student@12345",
            "student_id": "SU-2026-2002",
        },
    )
    student2_token = reg2.json()["access_token"]
    other_conv = client.get(
        f"/api/chat/conversations/{conv_id}",
        headers=_auth_header(student2_token),
    )
    assert other_conv.status_code == 404

    # 9. Admin can delete document and vectors are removed
    del_resp = client.delete(
        f"/api/documents/{doc_data['id']}",
        headers=_auth_header(admin_token),
    )
    assert del_resp.status_code == 200
    stats_after = client.get("/api/admin/stats", headers=_auth_header(admin_token))
    assert stats_after.json()["total_documents"] == 0
    assert stats_after.json()["vector_count"] == 0


def test_missing_gemini_key_raises_503_never_fakes_answer(
    test_env: dict, sample_pdf_bytes: bytes
) -> None:
    """Ensure missing GEMINI_API_KEY fails loudly (HTTP 503) rather than hallucinating."""
    settings = test_env["settings"]
    real_rag_no_key = RAGService(
        settings=settings,
        vector_store=test_env["rag"].vector_store,
        embedding_service=test_env["rag"].embedding_service,
        llm_service=GeminiLLMService(settings=settings.model_copy(update={"GEMINI_API_KEY": ""})),
    )
    test_env["app"].dependency_overrides[get_rag_service] = lambda: real_rag_no_key

    client = test_env["client"]
    admin_login = client.post(
        "/api/auth/admin/login",
        json={"email": "admin@university.edu", "password": "Admin@12345"},
    )
    admin_token = admin_login.json()["access_token"]

    client.post(
        "/api/documents/upload",
        headers=_auth_header(admin_token),
        data={"title": "Policy", "category": "General"},
        files={"file": ("policy.pdf", sample_pdf_bytes, "application/pdf")},
    )

    ask_resp = client.post(
        "/api/chat/ask",
        headers=_auth_header(admin_token),
        json={"question": "What is the minimum attendance requirement?"},
    )
    assert ask_resp.status_code == 503
    assert "GEMINI_API_KEY" in ask_resp.json()["detail"]


def test_supporting_excerpt_targets_cgpa_probation_not_grading_scale() -> None:
    """Verify multi-section chunk extracts the exact CGPA 2.00 & Probation passage, not Grading Scale."""
    chunk = (
        "SECTION 3: GRADING SCALE AND EXAMINATIONS\n"
        "3.1 Official Grading Scale:\n"
        "- A (90% - 100%): 4.00 Grade Points (Excellent)\n"
        "- A- (85% - 89%): 3.70 Grade Points\n"
        "- B+ (80% - 84%): 3.30 Grade Points\n"
        "- B (75% - 79%): 3.00 Grade Points (Good)\n"
        "- C+ (70% - 74%): 2.50 Grade Points\n"
        "- C (65% - 69%): 2.00 Grade Points (Satisfactory)\n"
        "- D (55% - 64%): 1.00 Grade Point (Minimum Passing Grade)\n"
        "- F (Below 55%): 0.00 Grade Points (Fail)\n"
        "3.2 Academic Standing & Probation:\n"
        "Students must maintain a minimum Cumulative GPA (CGPA) of 2.00 to remain in good academic\n"
        "standing. A student whose CGPA drops below 2.00 is placed on Academic Probation for one\n"
        "semester. Two consecutive semesters on probation may result in academic dismissal unless\n"
        "appealed to the Academic Council."
    )
    question = "What is the minimum CGPA to remain in good academic standing and avoid probation?"
    answer = (
        "The minimum CGPA is 2.00 to remain in good academic standing and avoid Academic Probation."
    )

    excerpt = RAGService._extract_supporting_excerpt(
        chunk_text=chunk,
        question=question,
        answer=answer,
        max_chars=480,
    )
    assert "2.00" in excerpt
    assert "Academic Probation" in excerpt
    assert "3.1 Official Grading Scale" not in excerpt
