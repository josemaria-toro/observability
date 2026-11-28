"""Repository that stores the batches and their logs with SQLAlchemy."""

import ipaddress
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid7

from sqlalchemy import CursorResult
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from observability.adapters.outbound.persistence.database_error_translation import (
    translate_database_error,
)
from observability.adapters.outbound.persistence.models.log_batch_model import LogBatchModel
from observability.adapters.outbound.persistence.models.log_model import LogModel
from observability.application.errors.storage_rejected_error import StorageRejectedError
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject


class SqlAlchemyLogBatchesRepository:
    """Adds a batch with `ON CONFLICT DO NOTHING`, and its logs only if the batch was new.

    The conflict clause names no column on purpose: naming one makes PostgreSQL require the
    privilege to read it, and the execution role can only insert. The primary key is the only
    unique constraint of the table, so it is the only conflict that can happen.
    """

    def __init__(self, session: AsyncSession) -> None:
        """Create the repository.

        Args:
            session: The session of the unit of work.
        """
        self._session = session

    async def add(
        self,
        batch_id: UUID,
        context: ApplicationContextValueObject,
        origin_ip: str | None,
        logs: Sequence[LogEntryValueObject],
    ) -> bool:
        """Add a batch and its logs to the session, without committing.

        The number of rows that the insert of the batch reports says whether it was new. It is used
        instead of `RETURNING` because reading would need a privilege that the worker does not have.

        Args:
            batch_id: The identifier of the batch, which is the identifier of its message.
            context: The application that sent the batch.
            origin_ip: The address the request came from, when it is known.
            logs: The logs of the batch.

        Returns:
            True if the batch is new, and False if it already existed.

        Raises:
            StorageUnavailableError: The database failed for a reason that can pass.
            StorageRejectedError: The database rejected the data.
        """
        address = self._parse_address(origin_ip)
        moment = datetime.now(UTC)
        try:
            inserted = cast(
                "CursorResult[Any]",
                await self._session.execute(
                    insert(LogBatchModel)
                    .values(id=batch_id, total_logs=len(logs), created_at=moment, updated_at=moment)
                    .on_conflict_do_nothing()
                ),
            )
            if inserted.rowcount == 0:
                return False
            await self._session.execute(
                insert(LogModel),
                [self._row(batch_id, context, address, log, moment) for log in logs],
            )
        except (SQLAlchemyError, OSError, TimeoutError) as error:
            raise translate_database_error(error) from error
        return True

    @staticmethod
    def _parse_address(
        origin_ip: str | None,
    ) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
        if origin_ip is None:
            return None
        try:
            return ipaddress.ip_address(origin_ip)
        except ValueError:
            raise StorageRejectedError("the origin IP is not an IP address") from None

    @staticmethod
    def _row(
        batch_id: UUID,
        context: ApplicationContextValueObject,
        address: ipaddress.IPv4Address | ipaddress.IPv6Address | None,
        log: LogEntryValueObject,
        moment: datetime,
    ) -> dict[str, Any]:
        return {
            # A UUIDv7 is ordered by time, so the inserts go to the end of the index.
            "id": uuid7(),
            "created_at": moment,
            "updated_at": moment,
            "batch_id": batch_id,
            "application": context.application,
            "environment": context.environment,
            "version": context.version,
            "host": context.host,
            "origin_ip": address,
            "timestamp": log.timestamp,
            "level": log.level.value,
            "message": log.message,
            "trace_id": log.trace_context.trace_id,
            "span_id": log.trace_context.span_id,
            "parent_span_id": log.trace_context.parent_span_id,
            "attributes": dict(log.attributes),
        }
