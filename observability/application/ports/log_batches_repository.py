"""Port to store a batch of logs."""

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject


class LogBatchesRepository(Protocol):
    """Stores a batch and its logs, once for each batch identifier."""

    async def add(
        self,
        batch_id: UUID,
        context: ApplicationContextValueObject,
        origin_ip: str | None,
        logs: Sequence[LogEntryValueObject],
    ) -> bool:
        """Add a batch and its logs to the current unit of work.

        Args:
            batch_id: The identifier of the batch, which is the identifier of its message.
            context: The application that sent the batch.
            origin_ip: The address the request came from, when it is known.
            logs: The logs of the batch.

        Returns:
            True if the batch is new, and False if a batch with that identifier already exists, in
            which case nothing is added.

        Raises:
            StorageUnavailableError: The storage failed for a reason that can pass.
            StorageRejectedError: The storage rejected the data.
        """
