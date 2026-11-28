"""Unit tests of the use case that persists a batch of logs."""

from uuid import UUID

import pytest
from fakes import InMemoryLogStore
from support import BILLING, make_log

from observability.application.commands.persist_logs.persist_logs_command import (
    PersistLogsCommand,
)
from observability.application.commands.persist_logs.persist_logs_use_case import (
    PersistLogsUseCase,
)
from observability.application.errors.storage_rejected_error import StorageRejectedError
from observability.application.errors.storage_unavailable_error import StorageUnavailableError

BATCH_ID = UUID("3f2b8c1e-9d4a-4e6b-8a57-1c2d3e4f5a6b")


def make_command(batch_id: UUID = BATCH_ID, logs: int = 3) -> PersistLogsCommand:
    return PersistLogsCommand(
        batch_id=batch_id,
        context=BILLING,
        origin_ip="198.51.100.20",
        logs=[make_log() for _ in range(logs)],
    )


async def test_store_the_logs_of_a_message() -> None:
    store = InMemoryLogStore()

    result = await PersistLogsUseCase(store.unit_of_work).handle(make_command())

    assert result.stored is True
    assert len(store.batches[BATCH_ID].logs) == 3


async def test_batch_record_of_a_message() -> None:
    store = InMemoryLogStore()

    await PersistLogsUseCase(store.unit_of_work).handle(make_command(logs=3))

    batch = store.batches[BATCH_ID]
    assert batch.batch_id == BATCH_ID
    assert batch.context == BILLING
    assert batch.origin_ip == "198.51.100.20"
    assert len(batch.logs) == 3


async def test_a_message_is_delivered_twice() -> None:
    store = InMemoryLogStore()
    use_case = PersistLogsUseCase(store.unit_of_work)

    first = await use_case.handle(make_command())
    second = await use_case.handle(make_command())

    assert (first.stored, second.stored) == (True, False)
    assert len(store.batches) == 1
    assert store.commits == 1


@pytest.mark.parametrize(
    "error", [StorageRejectedError("bad data"), StorageUnavailableError("down")]
)
async def test_a_log_cannot_be_stored(error: Exception) -> None:
    store = InMemoryLogStore(error=error)

    with pytest.raises(type(error)):
        await PersistLogsUseCase(store.unit_of_work).handle(make_command())

    assert store.batches == {}
    assert store.commits == 0
