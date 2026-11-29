"""Unit tests of the task of the retention: the cutoff, the report and the exit codes."""

import logging
from datetime import UTC, datetime, timedelta

import pytest
from fakes import InMemoryExpiredData

from observability import retention_bootstrap
from observability.adapters.inbound.workers.expired_data_task import ExpiredDataTask
from observability.application.commands.delete_expired_data.delete_expired_data_use_case import (
    DeleteExpiredDataUseCase,
)

NOW = datetime(2026, 11, 29, 3, 0, tzinfo=UTC)
NAMES = ("DATABASE_RETENTION_URL", "RETENTION_DAYS", "RETENTION_BATCH_SIZE")


def make_task(data: InMemoryExpiredData, days: int = 90, batch_size: int = 100) -> ExpiredDataTask:
    return ExpiredDataTask(DeleteExpiredDataUseCase(data), days, batch_size, clock=lambda: NOW)


async def test_the_cutoff_is_the_moment_of_the_run_minus_the_retention() -> None:
    data = InMemoryExpiredData(logs=[NOW - timedelta(days=91), NOW - timedelta(days=89)])

    result = await make_task(data).run()

    assert result.deleted_logs == 1
    assert {call[1] for call in data.calls} == {NOW - timedelta(days=90)}


async def test_the_cutoff_is_taken_once_for_the_whole_run() -> None:
    moments = iter([NOW, NOW + timedelta(days=30)])
    data = InMemoryExpiredData(logs=[NOW - timedelta(days=89)] * 250)
    task = ExpiredDataTask(DeleteExpiredDataUseCase(data), 90, 100, clock=lambda: next(moments))

    await task.run()

    assert len(data.logs) == 250
    assert {call[1] for call in data.calls} == {NOW - timedelta(days=90)}


async def test_run_that_deletes_data(caplog: pytest.LogCaptureFixture) -> None:
    data = InMemoryExpiredData(
        logs=[NOW - timedelta(days=100)] * 250, batches=[NOW - timedelta(days=100)] * 2
    )
    caplog.set_level(logging.INFO)

    await make_task(data).run()

    (record,) = [r for r in caplog.records if r.getMessage() == "Retention run finished"]
    assert (record.__dict__["deletedLogs"], record.__dict__["deletedBatches"]) == (250, 2)
    standard = set(logging.makeLogRecord({}).__dict__) | {"message", "asctime"}
    # Only counters, the cutoff and the duration: nothing of the content of a log.
    assert set(record.__dict__) - standard == {
        "cutoff",
        "deletedLogs",
        "deletedBatches",
        "durationSeconds",
    }


@pytest.fixture
def _environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in NAMES:
        monkeypatch.delenv(f"APP_{name}", raising=False)
    monkeypatch.chdir("/")


@pytest.mark.usefixtures("_environment")
def test_missing_connection_string_stops_the_command() -> None:
    with pytest.raises(SystemExit) as stop:
        retention_bootstrap.main()

    assert "APP_DATABASE_RETENTION_URL" in str(stop.value)
    assert "RABBITMQ" not in str(stop.value)


@pytest.mark.usefixtures("_environment")
def test_retention_that_is_not_valid_stops_the_command(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_DATABASE_RETENTION_URL", "postgresql+asyncpg://u:very-secret@h/db")
    monkeypatch.setenv("APP_RETENTION_DAYS", "0")

    with pytest.raises(SystemExit) as stop:
        retention_bootstrap.main()

    assert "APP_RETENTION_DAYS" in str(stop.value)
    assert "very-secret" not in str(stop.value)


@pytest.mark.usefixtures("_environment")
def test_database_that_is_not_available(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "APP_DATABASE_RETENTION_URL", "postgresql+asyncpg://u:very-secret@127.0.0.1:1/db"
    )

    with pytest.raises(SystemExit) as stop:
        retention_bootstrap.main()

    message = str(stop.value)
    assert message.startswith("The retention failed: The storage is not available")
    assert "very-secret" not in message
