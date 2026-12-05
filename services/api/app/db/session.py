from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def configure_database(url: str, *, null_pool: bool = False) -> None:
    """Create the process-wide async engine.

    The Supavisor transaction pooler requires asyncpg's statement cache to be
    disabled. Tests use NullPool so connections never cross event loops.
    """
    global _engine, _session_factory

    if not url:
        raise ValueError("database URL is required")

    options: dict[str, Any] = {
        "pool_pre_ping": True,
        "connect_args": {
            "statement_cache_size": 0,
            "server_settings": {"application_name": "rolefizz-api"},
        },
    }
    if null_pool:
        options["poolclass"] = NullPool
    else:
        options["pool_size"] = 5
        options["max_overflow"] = 5

    _engine = create_async_engine(url, **options)
    _session_factory = async_sessionmaker(_engine, expire_on_commit=False)


def get_engine() -> AsyncEngine:
    if _engine is None:
        raise RuntimeError("Database is not configured")
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    if _session_factory is None:
        raise RuntimeError("Database is not configured")
    return _session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    """Yield a session without implicit commit; write paths use session.begin()."""
    async with get_session_factory()() as session:
        yield session


async def dispose_database() -> None:
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_factory = None
