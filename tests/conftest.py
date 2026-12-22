"""Pytest fixtures for isolated API, RAG, and MySQL connectivity testing."""

from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from backend.api.deps import get_rag_service
from backend.core.config import Settings
from backend.core.security import hash_password
from backend.db.base import Base
from backend.db.models import User
from backend.db.session import build_engine, get_db
from backend.main import create_app
from backend.services.llm_service import GeminiLLMService, RetrievedContextItem
from backend.services.rag_service import RAGService


class DeterministicTestLLM(GeminiLLMService):
    """Test double simulating Gemini API responses strictly from retrieved context."""

    def is_configured(self) -> bool:
        return True

    def generate_grounded_answer(
        self,
        question: str,
        contexts: list[RetrievedContextItem],
        history: list[tuple[str, str]] | None = None,
    ) -> tuple[str, str]:
        # Verify strict prompt construction works with retrieved excerpts
        _prompt = self.build_prompt(question=question, contexts=contexts, history=history)
        top = contexts[0]
        page_str = f"Page {top.page_number}" if top.page_number else "TXT"
        answer = (
            f"Based on [Source 1] ({top.document_title}, {page_str}): "
            f"{top.content[:240].strip()}"
        )
        return answer, "gemini-2.5-flash (mocked-in-test)"


@pytest.fixture()
def sample_pdf_bytes(tmp_path: Path) -> bytes:
    """Create a real multi-page university policy PDF via PyMuPDF."""
    pdf_path = tmp_path / "university_exam_policy.pdf"
    doc = pymupdf.open()

    p1 = doc.new_page()
    p1.insert_textbox(
        pymupdf.Rect(50, 50, 540, 780),
        (
            "OFFICIAL EXAMINATION & ATTENDANCE POLICY\n\n"
            "Students must maintain at least 75% lecture attendance in every course "
            "to remain eligible for final university examinations. Medical exemptions "
            "require documentation submitted within 5 working days."
        ),
        fontsize=11,
    )

    p2 = doc.new_page()
    p2.insert_textbox(
        pymupdf.Rect(50, 50, 540, 780),
        (
            "MERIT SCHOLARSHIP & TUITION INSTALLMENT POLICY\n\n"
            "Undergraduate students achieving a semester GPA of 3.75 or higher with "
            "at least 15 credit hours receive a 50% Dean's Merit Tuition Scholarship. "
            "Tuition may be paid in three installments: 40%, 30%, and 30%."
        ),
        fontsize=11,
    )
    doc.save(pdf_path)
    doc.close()
    return pdf_path.read_bytes()


@pytest.fixture()
def test_env(tmp_path: Path):
    """Provide isolated SQLite test DB, ChromaDB directory, and FastAPI TestClient."""
    db_file = tmp_path / "test_smart_university.db"
    upload_dir = tmp_path / "uploads"
    chroma_dir = tmp_path / "chroma_db"
    log_dir = tmp_path / "logs"

    settings = Settings(
        DATABASE_URL=f"sqlite:///{db_file.as_posix()}",
        UPLOAD_DIR=str(upload_dir),
        CHROMA_PERSIST_DIR=str(chroma_dir),
        CHROMA_COLLECTION_NAME="test_university_docs",
        LOG_DIR=str(log_dir),
        SECRET_KEY="test-jwt-secret-key-for-pytest-suite-only",
        EMBEDDING_PROVIDER="local",
        RAG_SIMILARITY_THRESHOLD=0.22,
    )
    settings.ensure_directories()

    test_engine = build_engine(settings.DATABASE_URL)
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    # Seed admin user in test DB
    db = TestingSessionLocal()
    admin = User(
        full_name="Test Administrator",
        email="admin@university.edu",
        role="admin",
        hashed_password=hash_password("Admin@12345"),
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.close()

    test_rag = RAGService(
        settings=settings,
        llm_service=DeterministicTestLLM(settings=settings),
    )

    app = create_app()

    def _override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_rag_service] = lambda: test_rag

    with TestClient(app) as client:
        yield {
            "client": client,
            "settings": settings,
            "rag": test_rag,
            "session_factory": TestingSessionLocal,
            "app": app,
        }

    test_engine.dispose()
