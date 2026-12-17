"""Database engine, session factory and the get_db dependency."""
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


# Parent class of all tables in models.py.
class Base(DeclarativeBase):
    pass


# Create the connection to the PostgreSQL database.
# pool_pre_ping checks a pooled connection before use, so a dropped connection is replaced.
def make_engine(url: str, **kwargs):
    kwargs.setdefault("pool_pre_ping", True)
    return create_engine(url, **kwargs)


# One engine for the app; SessionLocal opens a new session per request.
engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


# Dependency: give each request its own database session and always close it.
def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
