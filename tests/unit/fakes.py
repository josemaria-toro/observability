"""In-memory fakes of the ports of the application."""

from collections import Counter
from collections.abc import Mapping, Sequence

from observability.application.errors.logs_not_published_error import LogsNotPublishedError
from observability.domain.enums.discard_reason import DiscardReason
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject


class PublishedBatch:
    def __init__(
        self,
        context: ApplicationContextValueObject,
        origin_ip: str | None,
        logs: Sequence[LogEntryValueObject],
    ) -> None:
        self.context = context
        self.origin_ip = origin_ip
        self.logs = logs


class InMemoryLogsPublisher:
    """Keeps the published batches, or fails like a broker that does not confirm."""

    def __init__(self, *, fails: bool = False) -> None:
        self.batches: list[PublishedBatch] = []
        self._fails = fails

    async def publish(
        self,
        context: ApplicationContextValueObject,
        origin_ip: str | None,
        logs: Sequence[LogEntryValueObject],
    ) -> None:
        if self._fails:
            raise LogsNotPublishedError("the broker did not confirm")
        self.batches.append(PublishedBatch(context, origin_ip, logs))


class InMemoryDiscardedLogsService:
    """Keeps what the use case records about the discarded logs."""

    def __init__(self) -> None:
        self.records: list[Mapping[DiscardReason, int]] = []

    def record(self, discarded: Mapping[DiscardReason, int]) -> None:
        self.records.append(Counter(discarded))
