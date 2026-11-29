"""Use case: delete the data that exceeded the retention."""

from collections.abc import Awaitable, Callable
from datetime import datetime

from observability.application.commands.delete_expired_data.delete_expired_data_command import (
    DeleteExpiredDataCommand,
)
from observability.application.ports.expired_data_repository import ExpiredDataRepository
from observability.application.results.delete_expired_data_result import DeleteExpiredDataResult


class DeleteExpiredDataUseCase:
    """Deletes the logs, and then the batches, that were stored before the cutoff, in batches."""

    def __init__(self, repository: ExpiredDataRepository) -> None:
        """Create the use case.

        Args:
            repository: Deletes the rows, each call in its own transaction.
        """
        self._repository = repository

    async def handle(self, command: DeleteExpiredDataCommand) -> DeleteExpiredDataResult:
        """Delete everything that was stored before the cutoff.

        The logs go first because they refer to their batch. What a batch deleted stays deleted
        if a later one fails, so the next run continues from there.

        Args:
            command: The cutoff and the size of a batch.

        Returns:
            How many logs and batches were deleted.

        Raises:
            StorageUnavailableError: The database failed for a reason that can pass.
            StorageRejectedError: The database rejected the operation.
        """
        deleted_logs = await self._delete_all(
            self._repository.delete_logs_before, command.cutoff, command.batch_size
        )
        deleted_batches = await self._delete_all(
            self._repository.delete_batches_before, command.cutoff, command.batch_size
        )
        return DeleteExpiredDataResult(deleted_logs=deleted_logs, deleted_batches=deleted_batches)

    @staticmethod
    async def _delete_all(
        delete: Callable[[datetime, int], Awaitable[int]], cutoff: datetime, batch_size: int
    ) -> int:
        total = 0
        while True:
            deleted = await delete(cutoff, batch_size)
            total += deleted
            # A batch smaller than the limit means that nothing else is due.
            if deleted < batch_size:
                return total
