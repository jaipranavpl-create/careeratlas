import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from . import config
from .config import DATABASE_URL

if config.IS_PRODUCTION:
    # Check before creating the engine, so a missing/unsafe setting gives an actionable message
    # instead of a SQLAlchemy URL parse error. Messages name the setting, never its value.
    _problems = config.production_problems()
    if _problems:
        raise RuntimeError("Refusing to start in production: " + "; ".join(_problems))

IS_SQLITE = DATABASE_URL.startswith("sqlite")

if IS_SQLITE:
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False}, future=True)
else:
    # Neon closes idle connections and may scale to zero: verify connections before use and
    # recycle them well within the idle timeout. Keep the pool small for the free tier.
    engine = create_engine(
        DATABASE_URL,
        future=True,
        pool_pre_ping=True,
        pool_recycle=280,
        pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
        max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "5")),
        connect_args={"connect_timeout": 15},
    )
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
