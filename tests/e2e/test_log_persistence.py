"""End-to-end test: a batch sent through gRPC is stored in the database by the worker."""

import asyncio
import signal
from collections.abc import AsyncIterator, Awaitable, Callable

import grpc
import pytest
from aio_pika.abc import AbstractChannel
from conftest import MIGRATOR, Database
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from support import make_entry, make_request

from observability.adapters.common.messaging.rabbit_mq_topology import (
    DEAD_LETTER_QUEUE_NAME,
    QUEUE_NAME,
)
from observability.adapters.inbound.grpc.log_ingestion_servicer import SERVICE_NAME
from observability.adapters.outbound.persistence.database_engine import create_database_engine
from observability.ingestion.v1.common_pb2 import Sender
from observability.ingestion.v1.log_ingestion_pb2 import (
    IngestLogsRequest,
    IngestLogsResponse,
)

pytestmark = pytest.mark.e2e

METHOD = f"/{SERVICE_NAME}/IngestLogs"


@pytest.fixture
async def migrator(database: Database) -> AsyncIterator[AsyncEngine]:
    """An engine of the migration account, which reads the tables and empties them first."""
    engine = create_database_engine(database.url(MIGRATOR), pool_size=2)
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE logs, log_batches"))
    yield engine
    await engine.dispose()


async def send(address: str, request: IngestLogsRequest) -> IngestLogsResponse:
    async with grpc.aio.insecure_channel(address) as grpc_channel:
        call = grpc_channel.unary_unary(
            METHOD,
            request_serializer=IngestLogsRequest.SerializeToString,
            response_deserializer=IngestLogsResponse.FromString,
        )
        return await call(request)  # type: ignore[no-any-return]


async def scalar(engine: AsyncEngine, sql: str) -> int:
    async with engine.connect() as connection:
        return int((await connection.execute(text(sql))).scalar_one())


async def until(condition: Callable[[], Awaitable[bool]], seconds: float = 30) -> None:
    async with asyncio.timeout(seconds):
        while not await condition():  # noqa: ASYNC110 - it polls the state of external systems
            await asyncio.sleep(0.2)


async def test_store_the_logs_of_a_message(
    migrator: AsyncEngine, platform: str, worker: asyncio.subprocess.Process
) -> None:
    request = make_request(make_entry(), make_entry(level="VERBOSE"), make_entry())

    response = await send(platform, request)

    assert (response.processed_count, response.failed_count) == (2, 1)

    async def stored() -> bool:
        return await scalar(migrator, "SELECT count(*) FROM logs") == 2

    await until(stored)
    async with migrator.connect() as connection:
        batch = (await connection.execute(text("SELECT total_logs FROM log_batches"))).scalar_one()
        row = (await connection.execute(text("SELECT * FROM logs LIMIT 1"))).mappings().one()
    assert batch == 2
    assert (row["application"], row["environment"], row["level"]) == ("billing", "pro", "INFO")
    assert str(row["origin_ip"]) == "127.0.0.1"


async def test_a_batch_with_nul_characters_is_stored_without_them(
    migrator: AsyncEngine,
    platform: str,
    worker: asyncio.subprocess.Process,
    channel: AbstractChannel,
) -> None:
    # The broker is shared by the tests of the session: earlier ones may have left messages here.
    dead_letters = await channel.declare_queue(DEAD_LETTER_QUEUE_NAME, passive=True)
    await dead_letters.purge()
    entry = make_entry(message="pay\x00ment late")
    entry.attributes["order\x00Id"] = "12\x0034"
    request = IngestLogsRequest(
        sender=Sender(application="bill\x00ing", environment="pro", version="1.4.0", host="node-1"),
        logs=[entry],
    )

    response = await send(platform, request)

    assert (response.processed_count, response.failed_count) == (1, 0)

    async def stored() -> bool:
        return await scalar(migrator, "SELECT count(*) FROM logs") == 1

    await until(stored)
    async with migrator.connect() as connection:
        row = (await connection.execute(text("SELECT * FROM logs"))).mappings().one()
    assert (row["application"], row["message"]) == ("billing", "payment late")
    assert row["attributes"] == {"orderId": "1234"}
    assert (await dead_letters.declare()).message_count == 0


async def test_an_environment_that_is_not_one_of_the_four_is_stored_as_pro(
    migrator: AsyncEngine,
    platform: str,
    worker: asyncio.subprocess.Process,
    channel: AbstractChannel,
) -> None:
    # The broker is shared by the tests of the session: earlier ones may have left messages here.
    dead_letters = await channel.declare_queue(DEAD_LETTER_QUEUE_NAME, passive=True)
    await dead_letters.purge()
    request = IngestLogsRequest(
        sender=Sender(
            application="billing", environment=" Staging ", version="1.4.0", host="node-1"
        ),
        logs=[make_entry()],
    )

    response = await send(platform, request)

    assert (response.processed_count, response.failed_count) == (1, 0)

    async def stored() -> bool:
        return await scalar(migrator, "SELECT count(*) FROM logs") == 1

    await until(stored)
    async with migrator.connect() as connection:
        environment = (await connection.execute(text("SELECT environment FROM logs"))).scalar_one()
    assert environment == "pro"
    assert (await dead_letters.declare()).message_count == 0


async def test_termination_signal_while_processing(
    migrator: AsyncEngine,
    platform: str,
    worker: asyncio.subprocess.Process,
    channel: AbstractChannel,
) -> None:
    batches = 20
    request = make_request(*(make_entry() for _ in range(100)))
    for _ in range(batches):
        await send(platform, request)

    worker.send_signal(signal.SIGTERM)
    returncode = await asyncio.wait_for(worker.wait(), timeout=60)

    assert returncode == 0

    async def every_message_is_accounted_for() -> bool:
        stored = await scalar(migrator, "SELECT count(*) FROM log_batches")
        queue = await channel.declare_queue(QUEUE_NAME, passive=True)
        return stored + int((await queue.declare()).message_count) == batches

    # A message is either stored or still in the queue: the worker finished what it had started.
    await until(every_message_is_accounted_for)
    incomplete = await scalar(
        migrator,
        "SELECT count(*) FROM log_batches b WHERE b.total_logs <> "
        "(SELECT count(*) FROM logs l WHERE l.batch_id = b.id)",
    )
    assert incomplete == 0
