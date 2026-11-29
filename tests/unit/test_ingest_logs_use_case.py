"""Unit tests of the use case that ingests a batch of logs."""

import logging
from datetime import UTC, datetime

import pytest
from fakes import InMemoryDiscardedLogsService, InMemoryLogsPublisher

from observability.adapters.outbound.discarded_logs.logging_discarded_logs_service import (
    LoggingDiscardedLogsService,
)
from observability.adapters.outbound.discarded_logs.null_discarded_logs_service import (
    NullDiscardedLogsService,
)
from observability.application.commands.ingest_logs.ingest_log_entry_command import (
    IngestLogEntryCommand,
)
from observability.application.commands.ingest_logs.ingest_logs_command import IngestLogsCommand
from observability.application.commands.ingest_logs.ingest_logs_use_case import IngestLogsUseCase
from observability.application.errors.empty_batch_error import EmptyBatchError
from observability.application.errors.logs_not_published_error import LogsNotPublishedError
from observability.application.errors.too_many_logs_error import TooManyLogsError
from observability.application.ports.discarded_logs_service import DiscardedLogsService
from observability.domain.enums.discard_reason import DiscardReason
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)

BILLING = ApplicationContextValueObject("billing", "prod", "1.4.0", "node-1")
NO_CONTEXT = ApplicationContextValueObject("", "", "", "")


def entry(
    level: str = "INFO",
    message: str = "ok",
    size_bytes: int = 100,
    attributes: dict[str, str] | None = None,
) -> IngestLogEntryCommand:
    return IngestLogEntryCommand(
        timestamp=datetime(2026, 11, 28, 10, 0, tzinfo=UTC),
        level=level,
        message=message,
        trace_id=None,
        span_id=None,
        parent_span_id=None,
        attributes=attributes or {},
        size_bytes=size_bytes,
    )


def batch(
    *logs: IngestLogEntryCommand, context: ApplicationContextValueObject = BILLING
) -> IngestLogsCommand:
    return IngestLogsCommand(context=context, origin_ip="198.51.100.20", logs=logs)


def make_use_case(
    publisher: InMemoryLogsPublisher,
    discarded: DiscardedLogsService | None = None,
    max_logs: int = 100,
    max_log_bytes: int = 16384,
) -> IngestLogsUseCase:
    return IngestLogsUseCase(
        publisher=publisher,
        discarded_logs=discarded or InMemoryDiscardedLogsService(),
        max_logs_per_batch=max_logs,
        max_log_bytes=max_log_bytes,
    )


async def test_send_a_batch_of_valid_logs() -> None:
    publisher = InMemoryLogsPublisher()

    await make_use_case(publisher).handle(batch(entry(), entry(), entry()))

    assert len(publisher.batches) == 1
    assert len(publisher.batches[0].logs) == 3


async def test_batch_without_application_data() -> None:
    publisher = InMemoryLogsPublisher()

    result = await make_use_case(publisher).handle(batch(entry(), context=NO_CONTEXT))

    assert result.processed_count == 1
    assert publisher.batches[0].context == NO_CONTEXT


async def test_batch_with_valid_and_invalid_logs() -> None:
    publisher = InMemoryLogsPublisher()
    logs = (entry(), entry(level="VERBOSE"), entry(), entry(message=""), entry())

    await make_use_case(publisher).handle(batch(*logs))

    assert len(publisher.batches) == 1
    assert len(publisher.batches[0].logs) == 3


async def test_batch_with_only_invalid_logs() -> None:
    publisher = InMemoryLogsPublisher()

    result = await make_use_case(publisher).handle(batch(entry(level="X"), entry(message="")))

    assert publisher.batches == []
    assert (result.processed_count, result.failed_count) == (0, 2)


async def test_counters_batch_with_valid_and_invalid_logs() -> None:
    publisher = InMemoryLogsPublisher()
    logs = (entry(), entry(level="VERBOSE"), entry(), entry(message=""), entry())

    result = await make_use_case(publisher).handle(batch(*logs))

    assert (result.processed_count, result.failed_count) == (3, 2)


async def test_counters_batch_with_only_valid_logs() -> None:
    publisher = InMemoryLogsPublisher()

    result = await make_use_case(publisher).handle(batch(*(entry() for _ in range(4))))

    assert (result.processed_count, result.failed_count) == (4, 0)


async def test_batch_over_the_maximum() -> None:
    publisher = InMemoryLogsPublisher()

    with pytest.raises(TooManyLogsError):
        await make_use_case(publisher, max_logs=100).handle(batch(*(entry() for _ in range(101))))

    assert publisher.batches == []


async def test_batch_at_the_maximum() -> None:
    publisher = InMemoryLogsPublisher()

    result = await make_use_case(publisher, max_logs=100).handle(
        batch(*(entry() for _ in range(100)))
    )

    assert result.processed_count == 100


async def test_log_over_the_maximum_size() -> None:
    publisher = InMemoryLogsPublisher()
    oversized = entry(size_bytes=20 * 1024)

    result = await make_use_case(publisher, max_log_bytes=16 * 1024).handle(batch(oversized))

    assert publisher.batches == []
    assert (result.processed_count, result.failed_count) == (0, 1)


async def test_batch_without_logs() -> None:
    with pytest.raises(EmptyBatchError):
        await make_use_case(InMemoryLogsPublisher()).handle(batch())


async def test_the_broker_is_not_available() -> None:
    publisher = InMemoryLogsPublisher(fails=True)

    with pytest.raises(LogsNotPublishedError):
        await make_use_case(publisher).handle(batch(entry()))


async def test_registration_enabled(caplog: pytest.LogCaptureFixture) -> None:
    use_case = make_use_case(InMemoryLogsPublisher(), LoggingDiscardedLogsService())

    with caplog.at_level(logging.WARNING):
        await use_case.handle(batch(entry(level="VERBOSE")))

    (record,) = caplog.records
    assert record.__dict__["discardedLogs"] == {"invalid_level": 1}
    assert record.__dict__["totalDiscarded"] == 1


async def test_registration_disabled(caplog: pytest.LogCaptureFixture) -> None:
    use_case = make_use_case(InMemoryLogsPublisher(), NullDiscardedLogsService())

    with caplog.at_level(logging.DEBUG):
        result = await use_case.handle(batch(entry(level="VERBOSE")))

    assert caplog.records == []
    assert result.failed_count == 1


async def test_the_registration_only_receives_reasons_and_counts() -> None:
    discarded = InMemoryDiscardedLogsService()
    secret = entry(level="VERBOSE", message="card number 4111")

    await make_use_case(InMemoryLogsPublisher(), discarded).handle(batch(secret))

    assert discarded.records == [{DiscardReason.INVALID_LEVEL: 1}]


async def test_the_registration_is_not_called_when_nothing_is_discarded() -> None:
    discarded = InMemoryDiscardedLogsService()

    await make_use_case(InMemoryLogsPublisher(), discarded).handle(batch(entry()))

    assert discarded.records == []


async def test_the_origin_ip_reaches_the_publisher() -> None:
    publisher = InMemoryLogsPublisher()

    await make_use_case(publisher).handle(batch(entry()))

    assert publisher.batches[0].origin_ip == "198.51.100.20"


async def test_a_log_that_is_cleaned_is_processed_like_any_other() -> None:
    publisher = InMemoryLogsPublisher()

    result = await make_use_case(publisher).handle(batch(entry(message="pay\x00ment late")))

    assert (result.processed_count, result.failed_count) == (1, 0)
    assert publisher.batches[0].logs[0].message == "payment late"


async def test_a_log_that_is_over_the_maximum_only_because_of_its_nul_characters() -> None:
    publisher = InMemoryLogsPublisher()
    # The size is the one of the request as it was received, before the removal.
    oversized = entry(message="ok\x00", size_bytes=20 * 1024)

    result = await make_use_case(publisher, max_log_bytes=16 * 1024).handle(batch(oversized))

    assert (result.processed_count, result.failed_count) == (0, 1)
    assert publisher.batches == []


async def test_registration_of_a_log_whose_attributes_join_once_cleaned() -> None:
    discarded = InMemoryDiscardedLogsService()
    conflicting = entry(attributes={"order": "1", "order\x00": "2"})

    result = await make_use_case(InMemoryLogsPublisher(), discarded).handle(batch(conflicting))

    assert result.failed_count == 1
    assert discarded.records == [{DiscardReason.CONFLICTING_ATTRIBUTES: 1}]
    assert DiscardReason.CONFLICTING_ATTRIBUTES.value == "conflicting_attributes"
