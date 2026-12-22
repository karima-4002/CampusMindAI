"""Administrator dashboard analytics and student management routes."""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.api.deps import get_rag_service, require_admin
from backend.core.config import get_settings
from backend.db.models import Conversation, Document, DocumentChunk, Message, User
from backend.db.session import get_db
from backend.schemas.auth import UserOut
from backend.schemas.document import AdminStatsOut
from backend.services.rag_service import RAGService

router = APIRouter(prefix="/api/admin", tags=["Administration"])


@router.get("/stats", response_model=AdminStatsOut)
def get_admin_stats(
    admin_user: User = Depends(require_admin),  # noqa: ARG001
    db: Session = Depends(get_db),
    rag_service: RAGService = Depends(get_rag_service),
) -> AdminStatsOut:
    """Return platform-wide statistics for the administrator dashboard."""
    total_students = db.query(func.count(User.id)).filter(User.role == "student").scalar() or 0
    active_students = (
        db.query(func.count(User.id))
        .filter(User.role == "student", User.is_active.is_(True))
        .scalar()
        or 0
    )
    total_documents = db.query(func.count(Document.id)).scalar() or 0
    indexed_documents = (
        db.query(func.count(Document.id)).filter(Document.status == "indexed").scalar() or 0
    )
    failed_documents = (
        db.query(func.count(Document.id)).filter(Document.status == "failed").scalar() or 0
    )
    total_chunks = db.query(func.count(DocumentChunk.id)).scalar() or 0
    total_conversations = db.query(func.count(Conversation.id)).scalar() or 0
    total_messages = db.query(func.count(Message.id)).scalar() or 0

    return AdminStatsOut(
        total_students=total_students,
        active_students=active_students,
        total_documents=total_documents,
        indexed_documents=indexed_documents,
        failed_documents=failed_documents,
        total_chunks=total_chunks,
        total_conversations=total_conversations,
        total_messages=total_messages,
        vector_count=rag_service.vector_store.count(),
    )


@router.get("/students", response_model=list[UserOut])
def list_students(
    admin_user: User = Depends(require_admin),  # noqa: ARG001
    db: Session = Depends(get_db),
) -> list[UserOut]:
    """List all registered student accounts."""
    students = db.query(User).filter(User.role == "student").order_by(User.created_at.desc()).all()
    return [UserOut.model_validate(s) for s in students]


@router.patch("/students/{user_id}/toggle-active", response_model=UserOut)
def toggle_student_active(
    user_id: int,
    admin_user: User = Depends(require_admin),  # noqa: ARG001
    db: Session = Depends(get_db),
) -> UserOut:
    """Activate or deactivate a student account."""
    student = db.query(User).filter(User.id == user_id, User.role == "student").first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found.",
        )
    student.is_active = not student.is_active
    db.commit()
    db.refresh(student)
    return UserOut.model_validate(student)


@router.get("/logs")
def get_system_logs(
    lines: int = Query(default=120, ge=10, le=500),
    admin_user: User = Depends(require_admin),  # noqa: ARG001
) -> dict:
    """Return the most recent lines from the backend application log file."""
    log_path = Path(get_settings().LOG_DIR) / "smart_university_assistant.log"
    if not log_path.exists():
        return {"log_file": str(log_path), "lines": []}

    content = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    return {"log_file": str(log_path), "lines": content[-lines:]}
