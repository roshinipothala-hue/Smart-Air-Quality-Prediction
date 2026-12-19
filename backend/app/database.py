from __future__ import annotations

import logging
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


def _build_engine():
    settings = get_settings()
    url = settings.database_url
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True, future=True)
    return engine


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def get_db_backend_info() -> dict:
    url = get_settings().database_url
    dialect = engine.dialect.name
    postgis = False
    timescale = False
    if dialect == "postgresql":
        try:
            with engine.connect() as conn:
                postgis = bool(
                    conn.execute(
                        text("SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname='postgis')")
                    ).scalar()
                )
                timescale = bool(
                    conn.execute(
                        text("SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname='timescaledb')")
                    ).scalar()
                )
        except Exception as exc:
            logger.warning("Could not query PostgreSQL extensions: %s", exc)
    return {
        "dialect": dialect,
        "is_sqlite_fallback": dialect == "sqlite",
        "postgis_enabled": postgis,
        "timescaledb_enabled": timescale,
        "url_scheme": url.split("://", 1)[0] if "://" in url else "unknown",
    }


def init_db() -> None:
    # Ensure all models are imported before creating tables
    from app.models import forecast, monitoring_station, observation, weather  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
