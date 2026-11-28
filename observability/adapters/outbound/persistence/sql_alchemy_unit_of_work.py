"""Unit of work that wraps a SQLAlchemy session."""

from types import TracebackType
from typing import Self

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from observability.adapters.outbound.persistence.database_error_translation import (
    translate_database_error,
)
from observability.adapters.outbound.persistence.sql_alchemy_log_batches_repository import (
    SqlAlchemyLogBatchesRepository,
)


class SqlAlchemyUnitOfWork:
    """One transaction for one batch: what is not committed is rolled back when it ends."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Create the unit of work.

        Args:
            session_factory: Creates the session of this unit of work.
        """
        self._session = session_factory()
        self.log_batches = SqlAlchemyLogBatchesRepository(self._session)

    async def __aenter__(self) -> Self:
        """Start the unit of work."""
        return self

    async def __aexit__(
        self,
        error_type: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """End the unit of work. Closing the session rolls back what was not committed."""
        await self._session.close()

    async def commit(self) -> None:
        """Commit the transaction.

        Raises:
            StorageUnavailableError: The database failed for a reason that can pass.
            StorageRejectedError: The database rejected the data.
        """
        try:
            await self._session.commit()
        except (SQLAlchemyError, OSError, TimeoutError) as error:
            raise translate_database_error(error) from error
