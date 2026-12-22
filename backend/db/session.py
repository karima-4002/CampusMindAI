"""Database engine, MySQL auto-provisioning, session factory, and health checks."""

from collections.abc import Generator
from typing import Any

import pymysql
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

from backend.core.config import get_settings
from backend.core.logging_config import logger
from backend.db.base import Base


def ensure_mysql_database_exists(database_url: str | URL) -> None:
    """Create the target MySQL database if it does not already exist on the server."""
    parsed = database_url if isinstance(database_url, URL) else make_url(database_url)
    if not parsed.drivername.startswith("mysql") or not parsed.database:
        return

    db_name = parsed.database
    conn = pymysql.connect(
        host=parsed.host or "localhost",
        port=parsed.port or 3306,
        user=parsed.username or "root",
        password=parsed.password or "",
        charset="utf8mb4",
        autocommit=True,
    )
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        conn.close()


def build_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine configured for XAMPP MySQL (PyMySQL) or SQLite."""
    url = database_url or get_settings().DATABASE_URL
    is_sqlite = url.startswith("sqlite")
    kwargs: dict[str, Any] = {"pool_pre_ping": True}

    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = 10
        kwargs["max_overflow"] = 20
        kwargs["pool_recycle"] = 3600

    engine = create_engine(url, **kwargs)

    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection: Any, _record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per FastAPI request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine: Engine | None = None) -> None:
    """Create target MySQL database if needed and initialize all ORM tables."""
    import backend.db.models  # noqa: F401  # Register all ORM models

    eng = target_engine or engine
    if eng.dialect.name == "mysql":
        ensure_mysql_database_exists(eng.url)

    Base.metadata.create_all(bind=eng)
    logger.info("Database schema verified/initialized (%s)", eng.dialect.name)


def check_db_connection(target_engine: Engine | None = None) -> bool:
    """Return True if database accepts a simple SELECT 1 health check."""
    eng = target_engine or engine
    try:
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.error("Database connectivity check failed: %s", exc)
        return False
