"""Integration tests of the ingestion API through a real gRPC channel and an in-memory publisher."""

from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass

import grpc
import pytest
from fakes import InMemoryLogsPublisher
from support import make_entry, make_request

from observability.adapters.inbound.grpc.ingestion_server import create_server
from observability.adapters.inbound.grpc.ingestion_service_binding import IngestionServiceBinding
from observability.adapters.inbound.grpc.log_ingestion_servicer import (
    SERVICE_NAME,
    LogIngestionServicer,
)
from observability.adapters.inbound.grpc.origin_ip_resolver import OriginIpResolver
from observability.adapters.outbound.discarded_logs.null_discarded_logs_service import (
    NullDiscardedLogsService,
)
from observability.application.commands.ingest_logs.ingest_logs_use_case import IngestLogsUseCase
from observability.ingestion.v1.common_pb2 import Sender
from observability.ingestion.v1.log_ingestion_pb2 import (
    IngestLogsRequest,
    IngestLogsResponse,
)

pytestmark = pytest.mark.integration

METHOD = f"/{SERVICE_NAME}/IngestLogs"
Call = Callable[[IngestLogsRequest], Awaitable[IngestLogsResponse]]


@dataclass
class Ingestion:
    call: Call
    call_raw: Callable[[bytes], Awaitable[bytes]]
    publisher: InMemoryLogsPublisher


async def serve(
    publisher: InMemoryLogsPublisher, max_logs: int = 100, max_request_bytes: int = 2 * 1024 * 1024
) -> AsyncIterator[Ingestion]:
    use_case = IngestLogsUseCase(publisher, NullDiscardedLogsService(), max_logs, 16384)
    resolver = OriginIpResolver(behind_proxy=False, header="x-forwarded-for", trusted_proxies=None)
    server = create_server([LogIngestionServicer(use_case, resolver).binding()], max_request_bytes)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
        yield Ingestion(
            call=channel.unary_unary(
                METHOD,
                request_serializer=IngestLogsRequest.SerializeToString,
                response_deserializer=IngestLogsResponse.FromString,
            ),
            call_raw=channel.unary_unary(METHOD),
            publisher=publisher,
        )
    await server.stop(grace=None)


@pytest.fixture
async def ingestion() -> AsyncIterator[Ingestion]:
    async for value in serve(InMemoryLogsPublisher()):
        yield value


@pytest.fixture
async def ingestion_with_a_small_batch_limit() -> AsyncIterator[Ingestion]:
    async for value in serve(InMemoryLogsPublisher(), max_logs=100, max_request_bytes=4096):
        yield value


@pytest.fixture
async def ingestion_without_broker() -> AsyncIterator[Ingestion]:
    async for value in serve(InMemoryLogsPublisher(fails=True)):
        yield value


async def test_send_a_batch_of_valid_logs(ingestion: Ingestion) -> None:
    response = await ingestion.call(make_request(make_entry(), make_entry(), make_entry()))

    assert (response.processed_count, response.failed_count) == (3, 0)
    assert len(ingestion.publisher.batches[0].logs) == 3


async def test_batch_with_valid_and_invalid_logs(ingestion: Ingestion) -> None:
    logs = [make_entry(), make_entry(level="VERBOSE"), make_entry(), make_entry(message="")]

    response = await ingestion.call(make_request(*logs, make_entry()))

    assert (response.processed_count, response.failed_count) == (3, 2)


async def test_batch_with_only_invalid_logs(ingestion: Ingestion) -> None:
    response = await ingestion.call(make_request(make_entry(level="X"), make_entry(message="")))

    assert (response.processed_count, response.failed_count) == (0, 2)
    assert ingestion.publisher.batches == []


async def test_the_origin_ip_is_the_address_of_the_connection(ingestion: Ingestion) -> None:
    await ingestion.call(make_request(make_entry()))

    assert ingestion.publisher.batches[0].origin_ip == "127.0.0.1"


async def test_batch_without_logs(ingestion: Ingestion) -> None:
    with pytest.raises(grpc.aio.AioRpcError) as error:
        await ingestion.call(make_request())

    assert error.value.code() is grpc.StatusCode.INVALID_ARGUMENT


async def test_batch_over_the_maximum() -> None:
    async for ingestion in serve(InMemoryLogsPublisher(), max_logs=2):
        with pytest.raises(grpc.aio.AioRpcError) as error:
            await ingestion.call(make_request(*(make_entry() for _ in range(3))))

        assert error.value.code() is grpc.StatusCode.RESOURCE_EXHAUSTED
        assert ingestion.publisher.batches == []


async def test_request_over_the_maximum_size(ingestion_with_a_small_batch_limit: Ingestion) -> None:
    big = make_request(make_entry(message="x" * 8000))

    with pytest.raises(grpc.aio.AioRpcError) as error:
        await ingestion_with_a_small_batch_limit.call(big)

    assert error.value.code() is grpc.StatusCode.RESOURCE_EXHAUSTED


async def test_the_broker_is_not_available(ingestion_without_broker: Ingestion) -> None:
    with pytest.raises(grpc.aio.AioRpcError) as error:
        await ingestion_without_broker.call(make_request(make_entry()))

    assert error.value.code() is grpc.StatusCode.UNAVAILABLE


async def test_an_unreadable_request_is_an_invalid_argument(ingestion: Ingestion) -> None:
    with pytest.raises(grpc.aio.AioRpcError) as error:
        await ingestion.call_raw(b"\xff\xff\xff not a protobuf message")

    assert error.value.code() is grpc.StatusCode.INVALID_ARGUMENT


async def test_a_batch_with_nul_characters_is_published_without_them(
    ingestion: Ingestion,
) -> None:
    entry = make_entry(message="pay\x00ment late")
    entry.attributes["order\x00Id"] = "12\x0034"
    request = IngestLogsRequest(
        sender=Sender(application="bill\x00ing", environment="pro", version="1.4.0", host="node-1"),
        logs=[entry],
    )

    response = await ingestion.call(request)

    assert (response.processed_count, response.failed_count) == (1, 0)
    (batch,) = ingestion.publisher.batches
    assert batch.context.application == "billing"
    assert batch.logs[0].message == "payment late"
    assert batch.logs[0].attributes == {"orderId": "1234"}


@pytest.mark.parametrize(("sent", "expected"), [(" Dev ", "dev"), ("staging", "pro"), ("", "pro")])
async def test_the_environment_is_published_normalized(
    ingestion: Ingestion, sent: str, expected: str
) -> None:
    request = IngestLogsRequest(
        sender=Sender(application="billing", environment=sent, version="1.4.0", host="node-1"),
        logs=[make_entry()],
    )

    response = await ingestion.call(request)

    assert (response.processed_count, response.failed_count) == (1, 0)
    assert ingestion.publisher.batches[0].context.environment == expected


async def test_a_batch_without_sender_is_processed_with_an_empty_sender(
    ingestion: Ingestion,
) -> None:
    response = await ingestion.call(IngestLogsRequest(logs=[make_entry()]))

    assert (response.processed_count, response.failed_count) == (1, 0)
    assert ingestion.publisher.batches[0].context.environment == "pro"
    assert ingestion.publisher.batches[0].context.application == ""


async def test_the_server_serves_the_call_of_every_binding() -> None:
    """A second entity needs no change of the server: its binding is enough."""

    async def count_the_logs(request: IngestLogsRequest, context: object) -> IngestLogsResponse:
        return IngestLogsResponse(processed_count=len(request.logs), failed_count=0)

    second = IngestionServiceBinding(
        service_name="observability.ingestion.v1.SecondIngestionService",
        rpc_name="IngestSeconds",
        handler=count_the_logs,
        request_class=IngestLogsRequest,
        response_class=IngestLogsResponse,
    )
    use_case = IngestLogsUseCase(InMemoryLogsPublisher(), NullDiscardedLogsService(), 100, 16384)
    resolver = OriginIpResolver(behind_proxy=False, header="x-forwarded-for", trusted_proxies=None)
    bindings = [LogIngestionServicer(use_case, resolver).binding(), second]
    server = create_server(bindings, 2 * 1024 * 1024)
    port = server.add_insecure_port("127.0.0.1:0")
    await server.start()
    try:
        async with grpc.aio.insecure_channel(f"127.0.0.1:{port}") as channel:
            for method in (
                METHOD,
                "/observability.ingestion.v1.SecondIngestionService/IngestSeconds",
            ):
                call = channel.unary_unary(
                    method,
                    request_serializer=IngestLogsRequest.SerializeToString,
                    response_deserializer=IngestLogsResponse.FromString,
                )
                response = await call(make_request(make_entry(), make_entry()))
                assert response.processed_count == 2
    finally:
        await server.stop(grace=None)
