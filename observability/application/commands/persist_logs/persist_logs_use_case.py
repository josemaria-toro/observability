"""Use case: persist a batch of logs."""

from collections.abc import Callable

from observability.application.commands.persist_logs.persist_logs_command import PersistLogsCommand
from observability.application.ports.unit_of_work import UnitOfWork
from observability.application.results.persist_logs_result import PersistLogsResult


class PersistLogsUseCase:
    """Stores a batch and its logs in one transaction; a batch stored before is ignored."""

    def __init__(self, unit_of_work: Callable[[], UnitOfWork]) -> None:
        """Create the use case.

        Args:
            unit_of_work: Creates the transaction of a batch.
        """
        self._unit_of_work = unit_of_work

    async def handle(self, command: PersistLogsCommand) -> PersistLogsResult:
        """Persist a batch.

        Args:
            command: The batch.

        Returns:
            Whether the batch was stored now or it was a duplicate.

        Raises:
            StorageUnavailableError: The storage failed for a reason that can pass.
            StorageRejectedError: The storage rejected the data.
        """
        async with self._unit_of_work() as unit_of_work:
            stored = await unit_of_work.log_batches.add(
                command.batch_id, command.context, command.origin_ip, command.logs
            )
            if stored:
                await unit_of_work.commit()
        return PersistLogsResult(stored=stored)
