"""Creation of the engine and of the sessions of the database."""

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def create_database_engine(url: str, pool_size: int) -> AsyncEngine:
    """Create the engine, with a pool of a fixed size and the session time zone in UTC.

    Args:
        url: The database URL of the execution account, with the `postgresql+asyncpg` driver.
        pool_size: The connections of the pool. It never grows beyond that.

    Returns:
        The engine, to be disposed of when the process stops.
    """
    return create_async_engine(
        url,
        pool_size=pool_size,
        max_overflow=0,
        pool_pre_ping=True,
        connect_args={"server_settings": {"timezone": "UTC"}},
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Create the factory of sessions, one for each unit of work.

    Args:
        engine: The engine of the database.

    Returns:
        The factory.
    """
    return async_sessionmaker(engine, expire_on_commit=False)
