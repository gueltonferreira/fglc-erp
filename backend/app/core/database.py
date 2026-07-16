from collections.abc import AsyncGenerator
import os

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    pool_pre_ping=True,
)

_ENFORCE_DEVELOPMENT_CREATE = os.getenv('FGLC_ENFORCE_DEVELOPMENT_CREATE', '1') != '0'


@event.listens_for(engine.sync_engine, 'connect')
def _enable_development_create_policy(dbapi_connection, _connection_record) -> None:
    """Activate DB development-create policy on every production app connection."""
    if not _ENFORCE_DEVELOPMENT_CREATE:
        return
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("SELECT set_config('app.enforce_development_create_policy', 'on', false)")
    finally:
        cursor.close()


AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
