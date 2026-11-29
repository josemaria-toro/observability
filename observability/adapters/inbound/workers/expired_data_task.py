"""The scheduled task that deletes the data that exceeded the retention."""

import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from observability.application.commands.delete_expired_data.delete_expired_data_command import (
    DeleteExpiredDataCommand,
)
from observability.application.commands.delete_expired_data.delete_expired_data_use_case import (
    DeleteExpiredDataUseCase,
)
from observability.application.results.delete_expired_data_result import DeleteExpiredDataResult

_logger = logging.getLogger(__name__)


class ExpiredDataTask:
    """Runs the deletion once, with a cutoff that is taken when it starts.

    The report is one entry of the log with the cutoff, the rows deleted and the duration. It never
    holds the content of a log.
    """

    def __init__(
        self,
        use_case: DeleteExpiredDataUseCase,
        retention_days: int,
        batch_size: int,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """Create the task.

        Args:
            use_case: Deletes the data.
            retention_days: Days that the data is kept, counted from its storage.
            batch_size: Rows that a transaction deletes at most.
            clock: The current moment in UTC; the system clock when it is not given.
        """
        self._use_case = use_case
        self._retention = timedelta(days=retention_days)
        self._batch_size = batch_size
        self._clock = clock or (lambda: datetime.now(UTC))

    async def run(self) -> DeleteExpiredDataResult:
        """Delete what exceeded the retention and report it.

        Returns:
            How many logs and batches were deleted.

        Raises:
            StorageUnavailableError: The database failed for a reason that can pass.
            StorageRejectedError: The database rejected the operation.
        """
        started = time.monotonic()
        cutoff = self._clock() - self._retention
        result = await self._use_case.handle(
            DeleteExpiredDataCommand(cutoff=cutoff, batch_size=self._batch_size)
        )
        _logger.info(
            "Retention run finished",
            extra={
                "cutoff": cutoff.isoformat(),
                "deletedLogs": result.deleted_logs,
                "deletedBatches": result.deleted_batches,
                "durationSeconds": round(time.monotonic() - started, 3),
            },
        )
        return result
