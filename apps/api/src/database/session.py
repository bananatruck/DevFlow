"""The database file. Its tables are made on first use."""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

from src.database import models  # noqa: F401  (registers the tables)

_engine: AsyncEngine | None = None
make_session: async_sessionmaker[AsyncSession]


async def connect(url: str) -> None:
    global _engine, make_session
    _engine = create_async_engine(url)
    make_session = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)
    async with _engine.begin() as connection:
        await connection.run_sync(SQLModel.metadata.create_all)


async def close() -> None:
    if _engine:
        await _engine.dispose()


async def get_db() -> AsyncGenerator[AsyncSession]:
    async with make_session() as db:
        yield db
