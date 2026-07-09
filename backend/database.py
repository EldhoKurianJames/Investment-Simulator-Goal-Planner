"""
database.py
-----------
SQLAlchemy engine + session setup.

Designed to be swapped from SQLite (local dev) to PostgreSQL (production)
by changing the DATABASE_URL environment variable — no other code needs to change.

    SQLite    :  sqlite:///./data/nifty_simulator.db   (default)
    PostgreSQL:  postgresql://user:pass@host:5432/nifty_db

Phase 5 will add ORM models (SavedScenario table) on top of this base.
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    "sqlite:///./data/nifty_simulator.db",
)

# SQLite requires check_same_thread=False for use with FastAPI's thread pool.
# PostgreSQL does not need this; the dict is empty for non-SQLite URLs.
_connect_args: dict = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=_connect_args)

# ---------------------------------------------------------------------------
# Session factory
# ---------------------------------------------------------------------------

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# ---------------------------------------------------------------------------
# Declarative base (all ORM models inherit from this)
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Dependency: yields a DB session per request, always closes on exit
# ---------------------------------------------------------------------------

def get_db():
    """FastAPI dependency — inject with Depends(get_db) in route functions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Initialise all tables (called at app startup)
# ---------------------------------------------------------------------------

def init_db() -> None:
    """Create all tables defined by ORM models if they don't already exist."""
    # Import all models here so Base.metadata knows about them
    # (Phase 5 will add: from orm_models import SavedScenario)
    Base.metadata.create_all(bind=engine)
