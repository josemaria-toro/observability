"""Repository that deletes the logs and the batches that exceeded the retention."""

from datetime import datetime
from typing import Any, cast

from sqlalchemy import Delete, delete, select, tuple_
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from observability.adapters.outbound.persistence.database_error_translation import (
    translate_database_error,
)
from observability.adapters.outbound.persistence.models.log_batch_model import LogBatchModel
from observability.adapters.outbound.persistence.models.log_model import LogModel


class SqlAlchemyExpiredDataRepository:
    """Deletes the oldest rows first, and each call is a transaction of its own."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Create the repository.

        Args:
            session_factory: Creates the session of each call.
        """
        self._session_factory = session_factory

    async def delete_batches_before(self, cutoff: datetime, limit: int) -> int:
        """Delete the oldest batches that were stored before the cutoff.

        Args:
            cutoff: Only batches stored strictly before this moment are deleted.
            limit: The most rows that this call deletes.

        Returns:
            How many batches it deleted.

        Raises:
            StorageUnavailableError: The database failed for a reason that can pass.
            StorageRejectedError: The database rejected the operation.
        """
        due = (
            select(LogBatchModel.id)
            .where(LogBatchModel.created_at < cutoff)
            .order_by(LogBatchModel.created_at)
            .limit(limit)
        )
        return await self._delete(delete(LogBatchModel).where(LogBatchModel.id.in_(due)))

    async def delete_logs_before(self, cutoff: datetime, limit: int) -> int:
        """Delete the oldest logs that were stored before the cutoff.

        Args:
            cutoff: Only logs stored strictly before this moment are deleted.
            limit: The most rows that this call deletes.

        Returns:
            How many logs it deleted.

        Raises:
            StorageUnavailableError: The database failed for a reason that can pass.
            StorageRejectedError: The database rejected the operation.
        """
        due = (
            select(LogModel.id, LogModel.created_at)
            .where(LogModel.created_at < cutoff)
            .order_by(LogModel.created_at)
            .limit(limit)
        )
        return await self._delete(
            delete(LogModel).where(tuple_(LogModel.id, LogModel.created_at).in_(due))
        )

    async def _delete(self, statement: Delete) -> int:
        session = self._session_factory()
        try:
            result = cast("CursorResult[Any]", await session.execute(statement))
            await session.commit()
        except (SQLAlchemyError, OSError, TimeoutError) as error:
            raise translate_database_error(error) from error
        finally:
            await session.close()
        return int(result.rowcount)
