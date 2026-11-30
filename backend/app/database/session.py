"""Database connection setup using SQLAlchemy.

- engine:  the connection pool to PostgreSQL.
- SessionLocal: a factory that creates a Session (one unit of work with the DB).
- Base: the parent class every table model will inherit from.
- get_db: a FastAPI dependency that opens a session per request and always closes it.
"""
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

# pool_pre_ping checks a connection is alive before using it, which avoids
# errors after PostgreSQL restarts.
engine = create_engine(settings.database_url, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """All SQLAlchemy models inherit from this class."""


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()