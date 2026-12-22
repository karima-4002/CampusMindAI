"""Seed MySQL database with default admin, demo student, and sample RAG documents."""

import shutil
import sys
import uuid
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.core.config import get_settings  # noqa: E402
from backend.core.security import hash_password  # noqa: E402
from backend.db.models import Document, User  # noqa: E402
from backend.db.session import SessionLocal, init_db  # noqa: E402
from backend.services.rag_service import RAGService  # noqa: E402
from scripts.generate_sample_pdfs import generate_all_samples  # noqa: E402

SAMPLE_METADATA = {
    "academic_regulations_2026.pdf": (
        "Undergraduate Academic Regulations 2026",
        "Academic Regulations",
        "Official attendance requirements, credit load, grading scale, academic probation, and makeup exam rules.",
    ),
    "scholarships_and_tuition_policy.pdf": (
        "Tuition Fees, Installments & Scholarship Handbook",
        "Tuition & Scholarships",
        "Merit scholarships, need-based financial aid deadlines, 3-installment tuition plan, and refund policy.",
    ),
    "campus_services_guide.txt": (
        "Campus Services & Student Support Directory",
        "Campus Services",
        "Library hours, borrowing limits, IT Helpdesk, Campus Health Clinic, and Shuttle schedule.",
    ),
}


def seed() -> None:
    """Initialize schema, create demo accounts, and index sample university documents."""
    settings = get_settings()
    settings.ensure_directories()
    init_db()
    generate_all_samples()

    db = SessionLocal()
    rag = RAGService(settings=settings)
    try:
        # 1. Seed Admin
        admin = db.query(User).filter(User.email == settings.DEFAULT_ADMIN_EMAIL.lower()).first()
        if not admin:
            admin = User(
                full_name=settings.DEFAULT_ADMIN_NAME,
                email=settings.DEFAULT_ADMIN_EMAIL.lower(),
                role="admin",
                hashed_password=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
                is_active=True,
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)
            print(f"[Seed] Created admin: {admin.email} / {settings.DEFAULT_ADMIN_PASSWORD}")
        else:
            print(f"[Seed] Admin already exists: {admin.email}")

        # 2. Seed Demo Student
        demo_email = "student@university.edu"
        student = db.query(User).filter(User.email == demo_email).first()
        if not student:
            student = User(
                full_name="Sara Ahmed",
                email=demo_email,
                student_id="SU-2026-1001",
                department="Computer Science",
                semester="Semester 5",
                role="student",
                hashed_password=hash_password("Student@12345"),
                is_active=True,
            )
            db.add(student)
            db.commit()
            print(f"[Seed] Created demo student: {demo_email} / Student@12345")
        else:
            print(f"[Seed] Demo student already exists: {demo_email}")

        # 3. Seed & Index Sample Documents
        sample_dir = ROOT_DIR / "data" / "sample_docs"
        upload_dir = Path(settings.UPLOAD_DIR)
        for filename, (title, category, description) in SAMPLE_METADATA.items():
            existing = db.query(Document).filter(Document.filename == filename).first()
            if existing and existing.status == "indexed":
                print(f"[Seed] Sample already indexed: {filename}")
                continue

            src_path = sample_dir / filename
            stored_name = f"{uuid.uuid4().hex}_{filename}"
            dest_path = upload_dir / stored_name
            shutil.copy2(src_path, dest_path)

            doc = Document(
                title=title,
                filename=filename,
                stored_filename=stored_name,
                file_path=str(dest_path),
                file_type=src_path.suffix.lstrip(".").lower(),
                file_size=dest_path.stat().st_size,
                category=category,
                description=description,
                status="pending",
                uploaded_by=admin.id,
            )
            db.add(doc)
            db.commit()
            db.refresh(doc)
            indexed_doc = rag.ingest_document(db, doc)
            print(
                f"[Seed] Indexed '{indexed_doc.title}' -> status={indexed_doc.status}, "
                f"pages={indexed_doc.page_count}, chunks={indexed_doc.chunk_count}"
            )
    finally:
        db.close()


if __name__ == "__main__":
    seed()
