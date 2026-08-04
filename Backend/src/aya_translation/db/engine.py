"""
db/engine.py
~~~~~~~~~~~~
Async SQLAlchemy engine and session factory.

The engine is created once during app lifespan and stored on app.state.
All database connections go through this single engine.

SQLite notes:
  - connect_args={"check_same_thread": False} is required for SQLite + asyncio.
  - SQLite does not support pool_size; NullPool is used to avoid issues.

PostgreSQL notes:
  - Remove the SQLite-specific connect_args and use a proper pool when switching.
  - Set pool_size, max_overflow, pool_timeout via env vars as needed.
"""

from __future__ import annotations

import structlog
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool, StaticPool

logger = structlog.get_logger(__name__)


def create_engine(database_url: str) -> AsyncEngine:
    """
    Create an async SQLAlchemy engine tuned for the given URL dialect.

    SQLite uses StaticPool (single in-memory connection for tests) or NullPool
    (for file-based SQLite). PostgreSQL uses the default connection pool.
    """
    is_sqlite = database_url.startswith("sqlite")
    is_memory_sqlite = ":memory:" in database_url

    if is_memory_sqlite:
        # In-memory SQLite for tests: share a single connection
        engine = create_async_engine(
            database_url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            echo=False,
        )
    elif is_sqlite:
        # File-based SQLite for development
        engine = create_async_engine(
            database_url,
            connect_args={"check_same_thread": False},
            poolclass=NullPool,   # avoid "database is locked" with concurrent requests
            echo=False,
        )
    else:
        # PostgreSQL (production) — use default AsyncAdaptedQueuePool
        engine = create_async_engine(
            database_url,
            pool_pre_ping=True,    # detect stale connections
            pool_size=10,
            max_overflow=20,
            pool_timeout=30,
            echo=False,
        )

    logger.info(
        "database_engine_created",
        dialect=engine.dialect.name,
        database_url=_redact_url(database_url),
    )
    return engine


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """
    Return a session factory (async_sessionmaker).

    expire_on_commit=False: prevents SQLAlchemy from expiring attributes after
    commit, which would require an extra DB round-trip to access them.
    This is the recommended setting for async usage.
    """
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )


async def check_db_connection(engine: AsyncEngine) -> bool:
    """
    Execute a lightweight query to verify the DB is reachable.
    Used by the /ready health endpoint.
    Returns True if healthy, False otherwise.
    """
    from sqlalchemy import text

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.warning("database_connection_check_failed", error=str(exc))
        return False


def _redact_url(url: str) -> str:
    """Remove password from a database URL for safe logging."""
    try:
        from sqlalchemy.engine import make_url

        parsed = make_url(url)
        return parsed.render_as_string(hide_password=True)
    except Exception:
        return "<redacted>"
