"""Application configuration loaded from environment variables and .env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Strongly-typed application settings."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "Smart University Assistant"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000
    FRONTEND_URL: str = "http://localhost:8501"

    # Security & JWT
    SECRET_KEY: str = "change-this-super-secret-jwt-key-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # Database (XAMPP MySQL via PyMySQL)
    DATABASE_URL: str = "mysql+pymysql://root:change-me@localhost:3306/smart_university"

    # Storage paths
    UPLOAD_DIR: str = str(BASE_DIR / "data" / "uploads")
    CHROMA_PERSIST_DIR: str = str(BASE_DIR / "data" / "chroma_db")
    CHROMA_COLLECTION_NAME: str = "university_documents"
    LOG_DIR: str = str(BASE_DIR / "logs")
    MAX_UPLOAD_SIZE_MB: int = 25

    # AI / LLM Configuration
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    LLM_TEMPERATURE: float = 0.1
    LLM_MAX_OUTPUT_TOKENS: int = 1024

    # Embedding & RAG Configuration
    EMBEDDING_PROVIDER: Literal["local", "gemini"] = "local"
    CHUNK_SIZE: int = 800
    CHUNK_OVERLAP: int = 150
    RAG_TOP_K: int = 5
    RAG_SIMILARITY_THRESHOLD: float = 0.22

    # Optional n8n Automation Webhook
    N8N_WEBHOOK_URL: str = ""

    # Default Seed Accounts (change in .env for production)
    DEFAULT_ADMIN_EMAIL: str = "admin@university.edu"
    DEFAULT_ADMIN_PASSWORD: str = "Admin@12345"
    DEFAULT_ADMIN_NAME: str = "University Administrator"

    def ensure_directories(self) -> None:
        """Create required runtime directories if they do not exist."""
        Path(self.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
        Path(self.CHROMA_PERSIST_DIR).mkdir(parents=True, exist_ok=True)
        Path(self.LOG_DIR).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance and ensure storage directories exist."""
    settings = Settings()
    settings.ensure_directories()
    return settings
