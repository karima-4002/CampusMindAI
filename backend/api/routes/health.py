"""Health check endpoint reporting database, vector store, and LLM status."""

from fastapi import APIRouter, Depends

from backend.api.deps import get_rag_service
from backend.core.config import get_settings
from backend.db.session import check_db_connection, engine
from backend.services.rag_service import RAGService

router = APIRouter(prefix="/api/health", tags=["Health"])


@router.get("")
def health_check(rag_service: RAGService = Depends(get_rag_service)) -> dict:
    """Return service health and configuration readiness."""
    settings = get_settings()
    db_ok = check_db_connection()
    return {
        "status": "ok" if db_ok else "degraded",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database": {
            "connected": db_ok,
            "dialect": engine.dialect.name,
        },
        "rag": {
            "embedding_provider": settings.EMBEDDING_PROVIDER,
            "embedding_model": rag_service.embedding_service.model_name,
            "vector_count": rag_service.vector_store.count(),
            "gemini_configured": rag_service.llm_service.is_configured(),
            "gemini_model": settings.GEMINI_MODEL,
        },
    }
