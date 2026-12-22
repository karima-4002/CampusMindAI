"""Document management routes (admin upload/delete/reindex + student browsing)."""

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from backend.api.deps import get_current_user, get_rag_service, require_admin
from backend.core.config import get_settings
from backend.core.logging_config import logger
from backend.db.models import Document, User
from backend.db.session import get_db
from backend.schemas.document import DocumentDetailOut, DocumentOut
from backend.services.rag_service import RAGService

router = APIRouter(prefix="/api/documents", tags=["Documents"])

ALLOWED_EXTENSIONS = {".pdf", ".txt"}


@router.get("", response_model=list[DocumentOut])
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    """List documents (all for admins; indexed university documents for students)."""
    query = db.query(Document)
    if current_user.role != "admin":
        query = query.filter(Document.status == "indexed")
    docs = query.order_by(Document.created_at.desc()).all()
    return [DocumentOut.model_validate(doc) for doc in docs]


@router.get("/{document_id}", response_model=DocumentDetailOut)
def get_document_detail(
    document_id: int,
    admin_user: User = Depends(require_admin),  # noqa: ARG001
    db: Session = Depends(get_db),
) -> DocumentDetailOut:
    """Return document metadata and extracted chunks (admin only)."""
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    return DocumentDetailOut.model_validate(doc)


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(..., min_length=2, max_length=255),
    category: str = Form("General", max_length=100),
    description: str | None = Form(None),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
    rag_service: RAGService = Depends(get_rag_service),
) -> DocumentOut:
    """Upload a PDF or TXT document, extract text, chunk, embed, and store vectors."""
    settings = get_settings()
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a valid filename.",
        )

    original_name = Path(file.filename).name
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Only PDF (.pdf) and text (.txt) files are allowed.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    if ext == ".pdf" and not content.lstrip().startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PDF file header.",
        )

    upload_dir = Path(settings.UPLOAD_DIR).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    # Nom de stockage 100 % généré côté serveur (aucune partie du nom fourni par
    # l'utilisateur) : empêche toute traversée de chemin. Le nom d'origine reste
    # conservé uniquement en base pour l'affichage.
    safe_ext = ".pdf" if ext == ".pdf" else ".txt"
    stored_filename = f"{uuid.uuid4().hex}{safe_ext}"
    file_path = (upload_dir / stored_filename).resolve()
    if file_path.parent != upload_dir:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid upload path.",
        )
    file_path.write_bytes(content)

    document = Document(
        title=title.strip(),
        filename=original_name,
        stored_filename=stored_filename,
        file_path=str(file_path),
        file_type=ext.lstrip("."),
        file_size=len(content),
        category=category.strip() or "General",
        description=description.strip() if description else None,
        status="pending",
        uploaded_by=admin_user.id,
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    logger.info(
        "Admin id=%s uploaded '%s' (%d bytes), starting RAG ingestion",
        admin_user.id,
        original_name,
        len(content),
    )
    processed_doc = rag_service.ingest_document(db=db, document=document)
    return DocumentOut.model_validate(processed_doc)


@router.post("/{document_id}/reindex", response_model=DocumentOut)
def reindex_document(
    document_id: int,
    admin_user: User = Depends(require_admin),  # noqa: ARG001
    db: Session = Depends(get_db),
    rag_service: RAGService = Depends(get_rag_service),
) -> DocumentOut:
    """Re-run text extraction, chunking, and embedding generation for a document."""
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    processed = rag_service.ingest_document(db=db, document=doc)
    return DocumentOut.model_validate(processed)


@router.delete("/{document_id}", status_code=status.HTTP_200_OK)
def delete_document(
    document_id: int,
    admin_user: User = Depends(require_admin),  # noqa: ARG001
    db: Session = Depends(get_db),
    rag_service: RAGService = Depends(get_rag_service),
) -> dict:
    """Delete a document, its DB chunks, its ChromaDB vectors, and its stored file."""
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    rag_service.delete_document_vectors(document_id)

    file_path = Path(doc.file_path)
    if file_path.exists():
        try:
            file_path.unlink()
        except OSError as exc:
            logger.warning("Could not remove file %s: %s", file_path, exc)

    filename = doc.filename
    db.delete(doc)
    db.commit()

    logger.info("Deleted document id=%s ('%s')", document_id, filename)
    return {"message": f"Document '{filename}' deleted successfully.", "id": document_id}
