import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Read DATABASE_URL from environment (Render sets this automatically for Postgres).
# Falls back to a local SQLite file (gym.db) when running on your Mac.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./gym.db")

# Render sometimes gives URLs starting with "postgres://"; SQLAlchemy requires "postgresql://".
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# SQLite needs check_same_thread=False because FastAPI handles requests across threads.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# FastAPI Dependency Injection: opens a DB session per request and always closes it afterward.
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()