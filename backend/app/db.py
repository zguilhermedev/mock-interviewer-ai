"""Conexão com o Postgres (SQLAlchemy assíncrono, driver psycopg 3)."""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def init_engine(database_url: str) -> async_sessionmaker[AsyncSession]:
    global _engine, _sessionmaker
    _engine = create_async_engine(database_url, pool_pre_ping=True)
    _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _sessionmaker


def sessionmaker() -> async_sessionmaker[AsyncSession]:
    if _sessionmaker is None:
        raise RuntimeError("Banco não inicializado: chame init_engine() no início do app.")
    return _sessionmaker


async def create_schema(database_url: str) -> None:
    """Aplica as migrações do Alembic (ver app/migrations.py). Roda numa thread: o Alembic é síncrono."""
    import asyncio

    from app.migrations import aplicar

    await asyncio.to_thread(aplicar, database_url)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with sessionmaker()() as session:
        yield session


async def dispose() -> None:
    if _engine is not None:
        await _engine.dispose()
