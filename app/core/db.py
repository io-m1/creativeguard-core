"""
Database connection and session management.
Uses SQLAlchemy with connection pooling for production efficiency.
"""

from typing import Generator

from sqlalchemy import create_engine, event, Engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool

from app.core.config import settings
from app.core.models import Base


# Create engine with connection pooling
engine: Engine = create_engine(
    settings.database.url,
    poolclass=QueuePool,
    pool_size=settings.database.pool_size,
    max_overflow=settings.database.max_overflow,
    echo=settings.database.echo,
    pool_pre_ping=True,  # Verify connections before using
    connect_args={
        "connect_timeout": 10,
        "application_name": "creativeguard-core",
    },
)


# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """
    Dependency injection for database sessions.
    Automatically handles connection lifecycle.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Initialize database schema from models."""
    Base.metadata.create_all(bind=engine)


def drop_db() -> None:
    """Drop all tables (development/testing only)."""
    Base.metadata.drop_all(bind=engine)


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_conn, connection_record):
    """Configure PostgreSQL-specific settings on connection."""
    if "postgresql" in settings.database.url:
        cursor = dbapi_conn.cursor()
        # Enable UUID extension if not exists
        cursor.execute("CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\"")
        # Set application name for monitoring
        cursor.execute(
            "SET application_name = 'creativeguard-core'"
        )
        cursor.close()
