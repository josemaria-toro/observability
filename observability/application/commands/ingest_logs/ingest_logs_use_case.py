"""Use case: ingest a batch of logs."""

from collections import Counter
from collections.abc import Sequence

from observability.application.commands.ingest_logs.ingest_log_entry_command import (
    IngestLogEntryCommand,
)
from observability.application.commands.ingest_logs.ingest_logs_command import IngestLogsCommand
from observability.application.errors.empty_batch_error import EmptyBatchError
from observability.application.errors.too_many_logs_error import TooManyLogsError
from observability.application.ports.discarded_logs_service import DiscardedLogsService
from observability.application.ports.logs_publisher import LogsPublisher
from observability.application.results.ingest_logs_result import IngestLogsResult
from observability.domain.enums.discard_reason import DiscardReason
from observability.domain.errors.invalid_log_error import InvalidLogError
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject


class IngestLogsUseCase:
    """Validates the logs of a batch, ignores the invalid ones and publishes the valid ones."""

    def __init__(
        self,
        publisher: LogsPublisher,
        discarded_logs: DiscardedLogsService,
        max_logs_per_batch: int,
        max_log_bytes: int,
    ) -> None:
        """Create the use case.

        Args:
            publisher: Where the valid logs go.
            discarded_logs: Where the discarded logs are recorded.
            max_logs_per_batch: Maximum number of logs of a batch.
            max_log_bytes: Maximum encoded size of a log.
        """
        self._publisher = publisher
        self._discarded_logs = discarded_logs
        self._max_logs_per_batch = max_logs_per_batch
        self._max_log_bytes = max_log_bytes

    async def handle(self, command: IngestLogsCommand) -> IngestLogsResult:
        """Ingest a batch of logs.

        Args:
            command: The batch.

        Returns:
            How many logs were processed correctly and how many were not.

        Raises:
            EmptyBatchError: The batch has no logs.
            TooManyLogsError: The batch has more logs than the maximum.
            LogsNotPublishedError: The broker did not confirm the publication.
        """
        total = len(command.logs)
        if total == 0:
            raise EmptyBatchError
        if total > self._max_logs_per_batch:
            raise TooManyLogsError(received=total, maximum=self._max_logs_per_batch)
        valid, discarded = self._validate(command.logs)
        if valid:
            await self._publisher.publish(command.context, command.origin_ip, valid)
        if discarded:
            self._discarded_logs.record(discarded)
        return IngestLogsResult(processed_count=len(valid), failed_count=total - len(valid))

    def _validate(
        self, logs: Sequence[IngestLogEntryCommand]
    ) -> tuple[list[LogEntryValueObject], Counter[DiscardReason]]:
        valid: list[LogEntryValueObject] = []
        discarded: Counter[DiscardReason] = Counter()
        for entry in logs:
            if entry.size_bytes > self._max_log_bytes:
                discarded[DiscardReason.OVERSIZED_LOG] += 1
                continue
            try:
                valid.append(
                    LogEntryValueObject.create(
                        timestamp=entry.timestamp,
                        level=entry.level,
                        message=entry.message,
                        trace_id=entry.trace_id,
                        span_id=entry.span_id,
                        parent_span_id=entry.parent_span_id,
                        attributes=entry.attributes,
                    )
                )
            except InvalidLogError as error:
                discarded[error.reason] += 1
        return valid, discarded
