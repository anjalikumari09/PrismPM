"""SQLAlchemy database connection and session management."""

import os
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./prismpm.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all database tables if they do not exist and apply safe column migrations."""
    from database import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    if "prds" in inspector.get_table_names():
        existing_cols = {c["name"] for c in inspector.get_columns("prds")}
        with engine.begin() as conn:
            if "generation_source" not in existing_cols:
                conn.execute(text("ALTER TABLE prds ADD COLUMN generation_source VARCHAR(32) NOT NULL DEFAULT 'template'"))
            if "markdown_content" not in existing_cols:
                conn.execute(text("ALTER TABLE prds ADD COLUMN markdown_content TEXT"))
