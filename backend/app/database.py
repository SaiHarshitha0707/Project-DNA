from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy ORM models."""


def build_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine configured for MySQL (PyMySQL) with pooling."""
    url = database_url or settings.effective_database_url
    kwargs: dict = {
        "future": True,
        "pool_pre_ping": True,  # Reconnect automatically if MySQL closes idle connections
    }
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = settings.db_pool_size
        kwargs["max_overflow"] = settings.db_max_overflow
        kwargs["pool_recycle"] = settings.db_pool_recycle
        ca_path = Path(__file__).resolve().parent.parent / "ca.pem"
        if not ca_path.exists():
            ca_path = Path(__file__).resolve().parent / "ca.pem"
        if ca_path.exists():
            kwargs["connect_args"] = {"ssl": {"ca": str(ca_path)}}
    return create_engine(url, **kwargs)


_engine: Engine | None = None
_session_local: sessionmaker | None = None


def get_engine() -> Engine:
    """Lazily initialize and return the application SQLAlchemy Engine."""
    global _engine
    if _engine is None:
        _engine = build_engine()
    return _engine


def get_session_local() -> sessionmaker:
    """Return the sessionmaker bound to the active engine."""
    global _session_local
    if _session_local is None:
        _session_local = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=get_engine(),
            future=True,
        )
    return _session_local


def set_test_engine(engine: Engine) -> None:
    """Override engine and sessionmaker (used cleanly by automated tests)."""
    global _engine, _session_local
    _engine = engine
    _session_local = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
        future=True,
    )


def get_db():
    """FastAPI dependency yielding a scoped database session per request."""
    session_factory = get_session_local()
    db = session_factory()
    try:
        yield db
    finally:
        db.close()