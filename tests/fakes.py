"""In-memory fakes of the ports of the application."""

from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from observability.application.errors.logs_not_published_error import LogsNotPublishedError
from observability.application.errors.storage_unavailable_error import StorageUnavailableError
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


class StoredBatch:
    def __init__(
        self,
        batch_id: UUID,
        context: ApplicationContextValueObject,
        origin_ip: str | None,
        logs: Sequence[LogEntryValueObject],
    ) -> None:
        self.batch_id = batch_id
        self.context = context
        self.origin_ip = origin_ip
        self.logs = logs


class InMemoryLogStore:
    """The committed batches, shared by the transactions, with an optional failure to inject."""

    def __init__(self, error: BaseException | None = None) -> None:
        self.batches: dict[UUID, StoredBatch] = {}
        self.error = error
        self.fails_once = False
        self.commits = 0

    def unit_of_work(self) -> InMemoryUnitOfWork:
        return InMemoryUnitOfWork(self)


class InMemoryLogBatchesRepository:
    def __init__(self, unit_of_work: InMemoryUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def add(
        self,
        batch_id: UUID,
        context: ApplicationContextValueObject,
        origin_ip: str | None,
        logs: Sequence[LogEntryValueObject],
    ) -> bool:
        store = self._unit_of_work.store
        if batch_id in store.batches:
            return False
        self._unit_of_work.pending.append(StoredBatch(batch_id, context, origin_ip, logs))
        if store.error is not None:
            error = store.error
            if store.fails_once:
                store.error = None
            raise error
        return True


class InMemoryUnitOfWork:
    """A transaction that stores nothing unless it is committed."""

    def __init__(self, store: InMemoryLogStore) -> None:
        self.store = store
        self.pending: list[StoredBatch] = []
        self.log_batches = InMemoryLogBatchesRepository(self)

    async def __aenter__(self) -> InMemoryUnitOfWork:
        return self

    async def __aexit__(self, *error: object) -> None:
        self.pending = []

    async def commit(self) -> None:
        self.store.commits += 1
        for batch in self.pending:
            self.store.batches[batch.batch_id] = batch
        self.pending = []


class FakeIncomingMessage:
    """A message of the queue that records how it was settled."""

    def __init__(
        self, body: bytes = b"{}", headers: dict[str, Any] | None = None, message_id: str = "m-1"
    ) -> None:
        self.body = body
        self.headers = headers or {}
        self.message_id = message_id
        self.correlation_id = message_id
        self.timestamp = None
        self.content_type = "application/json"
        self.content_encoding = "utf-8"
        self.type = "logs.received"
        self.acked = False
        self.nacked_with_requeue: bool | None = None

    async def ack(self) -> None:
        self.acked = True

    async def nack(self, requeue: bool = True) -> None:
        self.nacked_with_requeue = requeue


class RecordingExchange:
    """An exchange that keeps what is published, or fails like a broker that refuses it."""

    def __init__(self, error: BaseException | None = None) -> None:
        self.error = error
        self.published: list[tuple[Any, str, dict[str, Any]]] = []

    async def publish(self, message: Any, routing_key: str, **options: Any) -> None:
        if self.error is not None:
            raise self.error
        self.published.append((message, routing_key, options))


class FakeQueue:
    """A queue that keeps its consumer and records that it was cancelled."""

    def __init__(self) -> None:
        self.callback: Any = None
        self.cancelled: list[str] = []

    async def consume(self, callback: Any) -> str:
        self.callback = callback
        return "consumer-1"

    async def cancel(self, tag: str) -> None:
        self.cancelled.append(tag)


class InMemoryExpiredData:
    """The moments of storage of the logs and the batches, with an optional failure to inject."""

    def __init__(self, logs: Sequence[datetime] = (), batches: Sequence[datetime] = ()) -> None:
        self.logs = list(logs)
        self.batches = list(batches)
        self.calls: list[tuple[str, datetime, int]] = []
        self.fail_on_call: int | None = None

    async def delete_logs_before(self, cutoff: datetime, limit: int) -> int:
        return self._delete("logs", self.logs, cutoff, limit)

    async def delete_batches_before(self, cutoff: datetime, limit: int) -> int:
        return self._delete("batches", self.batches, cutoff, limit)

    def _delete(self, table: str, moments: list[datetime], cutoff: datetime, limit: int) -> int:
        self.calls.append((table, cutoff, limit))
        if self.fail_on_call == len(self.calls):
            raise StorageUnavailableError("down")
        due = sorted(moment for moment in moments if moment < cutoff)[:limit]
        for moment in due:
            moments.remove(moment)
        return len(due)
