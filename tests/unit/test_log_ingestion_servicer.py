"""Unit tests of the translation between gRPC and the use case."""

from datetime import UTC, datetime
from typing import Any

import grpc
import pytest
from fakes import InMemoryDiscardedLogsService, InMemoryLogsPublisher

from observability.adapters.inbound.grpc.log_ingestion_servicer import LogIngestionServicer
from observability.adapters.inbound.grpc.origin_ip_resolver import OriginIpResolver
from observability.application.commands.ingest_logs.ingest_logs_use_case import IngestLogsUseCase
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)
from observability.ingestion.v1.common_pb2 import Sender
from observability.ingestion.v1.log_ingestion_pb2 import IngestLogsRequest, LogEntry


class AbortedCall(Exception):  # noqa: N818 - it stands for the abort of a gRPC call
    def __init__(self, code: grpc.StatusCode, details: str) -> None:
        super().__init__(details)
        self.code = code


class FakeContext:
    def __init__(self, metadata: tuple[tuple[str, str | bytes], ...] = ()) -> None:
        self._metadata = metadata

    def peer(self) -> str:
        return "ipv4:198.51.100.20:54321"

    def invocation_metadata(self) -> tuple[tuple[str, str | bytes], ...]:
        return self._metadata

    async def abort(self, code: grpc.StatusCode, details: str) -> None:
        raise AbortedCall(code, details)


def make_entry(**changes: Any) -> LogEntry:
    entry = LogEntry(level="INFO", message="payment accepted")
    entry.timestamp.FromDatetime(datetime(2026, 11, 28, 10, 0, tzinfo=UTC))
    for name, value in changes.items():
        setattr(entry, name, value)
    return entry


def make_servicer(
    publisher: InMemoryLogsPublisher, max_logs: int = 100, max_log_bytes: int = 16384
) -> LogIngestionServicer:
    use_case = IngestLogsUseCase(publisher, InMemoryDiscardedLogsService(), max_logs, max_log_bytes)
    return LogIngestionServicer(use_case, OriginIpResolver(False, "x-forwarded-for", None))


def make_request(*entries: LogEntry) -> IngestLogsRequest:
    return IngestLogsRequest(
        sender=Sender(application="billing", environment="pro", version="1.4.0", host="node-1"),
        logs=entries,
    )


async def call(
    servicer: LogIngestionServicer, request: IngestLogsRequest | None, context: FakeContext
) -> Any:
    return await servicer.ingest_logs(request, context)  # type: ignore[arg-type]


async def test_a_batch_is_published_with_its_application_data_and_the_origin_ip() -> None:
    publisher = InMemoryLogsPublisher()

    response = await call(
        make_servicer(publisher), make_request(make_entry(), make_entry()), FakeContext()
    )

    assert (response.processed_count, response.failed_count) == (2, 0)
    (batch,) = publisher.batches
    assert batch.context.application == "billing"
    assert batch.origin_ip == "198.51.100.20"


async def test_the_sender_travels_in_its_own_message() -> None:
    publisher = InMemoryLogsPublisher()
    sender = Sender(application="billing", environment="uat", version="1.4.0", host="node-1")
    request = IngestLogsRequest(sender=sender, logs=[make_entry()])

    await call(make_servicer(publisher), request, FakeContext())

    assert publisher.batches[0].context == ApplicationContextValueObject(
        "billing", "uat", "1.4.0", "node-1"
    )


async def test_batch_without_sender() -> None:
    publisher = InMemoryLogsPublisher()
    request = IngestLogsRequest(logs=[make_entry()])

    response = await call(make_servicer(publisher), request, FakeContext())

    assert (response.processed_count, response.failed_count) == (1, 0)
    assert publisher.batches[0].context == ApplicationContextValueObject("", "pro", "", "")


async def test_the_nul_characters_do_not_reach_the_use_case() -> None:
    publisher = InMemoryLogsPublisher()
    request = IngestLogsRequest(
        sender=Sender(
            application="bill\x00ing", environment="pr\x00o", version="1.4\x00.0", host="no\x00de-1"
        ),
        logs=[make_entry(message="pay\x00ment")],
    )

    await call(make_servicer(publisher), request, FakeContext())

    (batch,) = publisher.batches
    assert batch.context == ApplicationContextValueObject("billing", "pro", "1.4.0", "node-1")
    assert batch.logs[0].message == "payment"


@pytest.mark.parametrize(
    ("sent", "expected"), [(" Dev ", "dev"), ("uat", "uat"), ("staging", "pro"), ("", "pro")]
)
async def test_the_environment_that_reaches_the_use_case_is_normalized(
    sent: str, expected: str
) -> None:
    publisher = InMemoryLogsPublisher()
    request = IngestLogsRequest(
        sender=Sender(application="billing", environment=sent, version="1.4.0", host="node-1"),
        logs=[make_entry()],
    )

    response = await call(make_servicer(publisher), request, FakeContext())

    assert (response.processed_count, response.failed_count) == (1, 0)
    assert publisher.batches[0].context.environment == expected


async def test_the_empty_trace_identifiers_of_a_log_mean_that_it_has_none() -> None:
    publisher = InMemoryLogsPublisher()

    await call(make_servicer(publisher), make_request(make_entry()), FakeContext())

    trace_context = publisher.batches[0].logs[0].trace_context
    assert (trace_context.trace_id, trace_context.span_id) == (None, None)


async def test_a_log_without_timestamp_is_not_processed() -> None:
    entry = LogEntry(level="INFO", message="no timestamp")

    response = await call(
        make_servicer(InMemoryLogsPublisher()), make_request(entry), FakeContext()
    )

    assert (response.processed_count, response.failed_count) == (0, 1)


async def test_a_log_with_a_timestamp_out_of_range_is_not_processed() -> None:
    entry = LogEntry(level="INFO", message="too far")
    entry.timestamp.seconds = 10**15

    response = await call(
        make_servicer(InMemoryLogsPublisher()), make_request(entry), FakeContext()
    )

    assert response.failed_count == 1


async def test_a_log_over_the_maximum_size_is_not_processed() -> None:
    publisher = InMemoryLogsPublisher()
    big = make_entry(message="x" * 2000)

    response = await call(
        make_servicer(publisher, max_log_bytes=1000), make_request(big, make_entry()), FakeContext()
    )

    assert (response.processed_count, response.failed_count) == (1, 1)


@pytest.mark.parametrize(
    ("request_factory", "publisher_fails", "max_logs", "status"),
    [
        (lambda: None, False, 100, grpc.StatusCode.INVALID_ARGUMENT),
        (lambda: make_request(), False, 100, grpc.StatusCode.INVALID_ARGUMENT),
        (
            lambda: make_request(make_entry(), make_entry()),
            False,
            1,
            grpc.StatusCode.RESOURCE_EXHAUSTED,
        ),
        (lambda: make_request(make_entry()), True, 100, grpc.StatusCode.UNAVAILABLE),
    ],
    ids=["unreadable", "empty", "over_the_maximum", "broker_unavailable"],
)
async def test_the_errors_of_the_use_case_become_grpc_statuses(
    request_factory: Any, publisher_fails: bool, max_logs: int, status: grpc.StatusCode
) -> None:
    servicer = make_servicer(InMemoryLogsPublisher(fails=publisher_fails), max_logs=max_logs)

    with pytest.raises(AbortedCall) as aborted:
        await call(servicer, request_factory(), FakeContext())

    assert aborted.value.code is status


async def test_binary_headers_are_not_used_to_resolve_the_origin_ip() -> None:
    publisher = InMemoryLogsPublisher()
    context = FakeContext(metadata=(("trace-bin", b"\x00\x01"), ("x-request", "abc")))

    await call(make_servicer(publisher), make_request(make_entry()), context)

    assert publisher.batches[0].origin_ip == "198.51.100.20"
