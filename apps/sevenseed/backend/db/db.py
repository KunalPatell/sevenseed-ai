# -*- coding: utf-8 -*-
"""
Sevenseed Hub - Database Connection & Session Management.

Supports PostgreSQL via DATABASE_URL environment variable, with a fail-safe
local SQLite fallback for development.
"""
import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

HERE = Path(__file__).resolve().parent
DEFAULT_SQLITE_PATH = HERE.parent / "db.sqlite3"

# DATABASE_URL from environment or fallback to SQLite
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

if not DATABASE_URL:
    DATABASE_URL = f"sqlite:///{DEFAULT_SQLITE_PATH}"
else:
    # Standardize PostgreSQL URL schema for psycopg2 (SQLAlchemy 2 defaults postgresql:// to psycopg3)
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg2://", 1)
    elif DATABASE_URL.startswith("postgresql://") and not DATABASE_URL.startswith("postgresql+"):
        DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg2://", 1)

# Configure engine connect args (SQLite needs check_same_thread=False)
connect_args = {"connect_timeout": 15}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

# What the hub is really storing data in, for /api/health. A silent fallback to
# SQLite on Render means every signup disappears at the next deploy, so it is
# reported, never hidden.
STORAGE = {"backend": "sqlite" if DATABASE_URL.startswith("sqlite") else "postgres", "fallback": False}

try:
    engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
    # Test connection
    with engine.connect() as conn:
        pass
except Exception as e:
    # Fallback to local SQLite on any PostgreSQL driver/connection failure
    # Never print the URL itself: it contains the database password.
    print(f"[db] ERROR: could not reach the configured Postgres database ({type(e).__name__}). "
          "Falling back to local SQLite - data will NOT survive a redeploy.")
    STORAGE = {"backend": "sqlite", "fallback": True, "error": type(e).__name__}
    DATABASE_URL = f"sqlite:///{DEFAULT_SQLITE_PATH}"
    connect_args = {"check_same_thread": False}
    engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI Dependency for database session management."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database schema tables with auto-migration for legacy SQLite tables."""
    try:
        from db import models  # noqa: F401  (registers every table)
        from sqlalchemy import inspect
        
        # An older version dropped the users/subscriptions tables here when
        # their columns looked outdated. On Postgres that would delete every
        # account, so schema drift is now only reported.
        inspector = inspect(engine)
        for table, needed in (("users", {"password_hash", "full_name"}), ("subscriptions", {"workspace_id"})):
            if inspector.has_table(table):
                cols = {c["name"] for c in inspector.get_columns(table)}
                if not needed <= cols:
                    print(f"[db] WARNING: table {table} is missing columns {sorted(needed - cols)}; migrate it by hand.")

        Base.metadata.create_all(bind=engine)
    except Exception as e:
        print(f"[db] init_db note: {e}")
