"""Unit tests of the deletion of the data that exceeded the retention."""

from datetime import UTC, datetime, timedelta

import pytest
from fakes import InMemoryExpiredData

from observability.application.commands.delete_expired_data.delete_expired_data_command import (
    DeleteExpiredDataCommand,
)
from observability.application.commands.delete_expired_data.delete_expired_data_use_case import (
    DeleteExpiredDataUseCase,
)
from observability.application.errors.storage_unavailable_error import StorageUnavailableError

CUTOFF = datetime(2026, 8, 30, 3, 0, tzinfo=UTC)
OLD = CUTOFF - timedelta(days=1)
RECENT = CUTOFF + timedelta(days=60)


def command(batch_size: int = 100) -> DeleteExpiredDataCommand:
    return DeleteExpiredDataCommand(cutoff=CUTOFF, batch_size=batch_size)


async def test_batch_older_than_the_retention() -> None:
    data = InMemoryExpiredData(logs=[OLD, OLD], batches=[OLD])

    result = await DeleteExpiredDataUseCase(data).handle(command())

    assert (result.deleted_logs, result.deleted_batches) == (2, 1)
    assert (data.logs, data.batches) == ([], [])


async def test_data_within_the_retention_is_kept() -> None:
    data = InMemoryExpiredData(logs=[OLD, RECENT], batches=[OLD, RECENT])

    await DeleteExpiredDataUseCase(data).handle(command())

    assert (data.logs, data.batches) == ([RECENT], [RECENT])


async def test_a_log_stored_exactly_at_the_cutoff_is_kept() -> None:
    data = InMemoryExpiredData(logs=[CUTOFF], batches=[CUTOFF])

    result = await DeleteExpiredDataUseCase(data).handle(command())

    assert (result.deleted_logs, result.deleted_batches) == (0, 0)


async def test_more_data_than_one_batch() -> None:
    data = InMemoryExpiredData(logs=[OLD] * 250)

    result = await DeleteExpiredDataUseCase(data).handle(command(batch_size=100))

    assert result.deleted_logs == 250
    assert [call[2] for call in data.calls if call[0] == "logs"] == [100, 100, 100]


async def test_the_cutoff_is_the_same_in_every_batch() -> None:
    data = InMemoryExpiredData(logs=[OLD] * 250, batches=[OLD] * 150)

    await DeleteExpiredDataUseCase(data).handle(command(batch_size=100))

    assert {call[1] for call in data.calls} == {CUTOFF}


async def test_the_logs_are_deleted_before_the_batches() -> None:
    data = InMemoryExpiredData(logs=[OLD] * 150, batches=[OLD] * 150)

    await DeleteExpiredDataUseCase(data).handle(command(batch_size=100))

    assert [call[0] for call in data.calls] == ["logs", "logs", "batches", "batches"]


async def test_failure_in_the_middle_of_a_run() -> None:
    data = InMemoryExpiredData(logs=[OLD] * 250)
    data.fail_on_call = 2

    with pytest.raises(StorageUnavailableError):
        await DeleteExpiredDataUseCase(data).handle(command(batch_size=100))

    assert len(data.logs) == 150
    data.fail_on_call = None
    result = await DeleteExpiredDataUseCase(data).handle(command(batch_size=100))
    assert result.deleted_logs == 150


async def test_nothing_to_delete() -> None:
    data = InMemoryExpiredData()

    result = await DeleteExpiredDataUseCase(data).handle(command())

    assert (result.deleted_logs, result.deleted_batches) == (0, 0)


async def test_two_runs_in_a_row() -> None:
    data = InMemoryExpiredData(logs=[OLD] * 5, batches=[OLD])
    use_case = DeleteExpiredDataUseCase(data)

    await use_case.handle(command())
    second = await use_case.handle(command())

    assert (second.deleted_logs, second.deleted_batches) == (0, 0)
