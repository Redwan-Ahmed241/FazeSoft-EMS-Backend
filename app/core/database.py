"""
app/core/database.py — Async SQLAlchemy engine connected to PostgreSQL.
"""
from typing import AsyncGenerator
from uuid import uuid4

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import settings

DATABASE_URL = settings.DATABASE_URL


def _unique_statement_name() -> str:
    # asyncpg's default names (__asyncpg_stmt_1__, ...) collide when the
    # Supabase pooler hands one server connection to several clients.
    return f"__asyncpg_{uuid4()}__"


def engine_options(url: str) -> dict:
    options = {
        "echo": False,
        "connect_args": {
            "prepared_statement_cache_size": 0,  # disables SQLAlchemy's own statement cache
            "prepared_statement_name_func": _unique_statement_name,
            "statement_cache_size": 0,  # disables asyncpg's own cache, used for its internal queries (e.g. JSON codec setup) that bypass the two settings above
            "command_timeout": 15,
        },
    }
    if (make_url(url).host or "").endswith(".pooler.supabase.com"):
        # The pooler already pools; a second pool in each serverless instance only holds connections open.
        options["poolclass"] = NullPool
    else:
        options.update(pool_pre_ping=True, pool_recycle=300, pool_size=15, max_overflow=25)
    return options


# Safe fallback engine for import-time check/compilation (e.g. on Vercel builds)
if not DATABASE_URL:
    engine = create_async_engine(
        "postgresql+asyncpg://postgres:dummy@localhost:5432/postgres",
        echo=False,
    )
else:
    engine = create_async_engine(DATABASE_URL, **engine_options(DATABASE_URL))

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency — yields an async DB session."""
    if not settings.DATABASE_URL:
        raise RuntimeError("DATABASE_URL environment variable is not configured.")
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
