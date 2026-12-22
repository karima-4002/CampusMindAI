"""FastAPI application entrypoint for Smart University Assistant."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from backend.api.routes import admin, auth, chat, documents, health
from backend.core.config import get_settings
from backend.core.logging_config import logger
from backend.core.security import hash_password
from backend.db.models import User
from backend.db.session import SessionLocal, init_db


def ensure_default_admin() -> None:
    """Create the initial administrator account from settings if no admin exists."""
    settings = get_settings()
    db = SessionLocal()
    try:
        admin_exists = db.query(User).filter(User.role == "admin").first()
        if not admin_exists:
            admin_user = User(
                full_name=settings.DEFAULT_ADMIN_NAME,
                email=settings.DEFAULT_ADMIN_EMAIL.lower().strip(),
                role="admin",
                hashed_password=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
                is_active=True,
            )
            db.add(admin_user)
            db.commit()
            logger.info("Seeded default administrator account: %s", admin_user.email)
    except Exception as exc:
        db.rollback()
        logger.warning("Skipping default admin seed: %s", exc)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema and seed initial admin on startup."""
    settings = get_settings()
    settings.ensure_directories()
    init_db()
    ensure_default_admin()
    logger.info("%s v%s backend started", settings.APP_NAME, settings.APP_VERSION)
    yield
    logger.info("Backend shutting down")


def create_app() -> FastAPI:
    """FastAPI application factory."""
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "AI-Powered University Information System backed by XAMPP MySQL, "
            "ChromaDB, PyMuPDF, and Google Gemini RAG."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.FRONTEND_URL, "http://localhost:8501", "http://127.0.0.1:8501"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(documents.router)
    app.include_router(chat.router)
    app.include_router(admin.router)

    @app.get("/")
    def root() -> dict:
        return {
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs_url": "/docs",
            "health_url": "/api/health",
        }

    return app


app = create_app()

# Monitoring Prometheus : expose /metrics (instance module-level uniquement : les tests
# appellent create_app() plusieurs fois, une double instrumentation lèverait
# "Duplicated timeseries").
Instrumentator().instrument(app).expose(app)
