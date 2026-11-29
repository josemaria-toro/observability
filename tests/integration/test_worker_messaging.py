"""Integration tests of the worker on a real RabbitMQ with its two accounts, without a database."""

import asyncio
import os
import sys
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

import pytest
from aio_pika import DeliveryMode, Message
from aio_pika.abc import AbstractChannel
from conftest import PROVISIONER
from fakes import InMemoryLogStore
from support import MESSAGE_ID, make_message_body

from observability.adapters.common.messaging.entities import LOGS
from observability.adapters.common.messaging.rabbit_mq_topology import (
    EXCHANGE_NAME,
    declare_topology,
)
from observability.adapters.common.messaging.topology_provisioner import provision_topology
from observability.adapters.inbound.workers.failed_message_handler import FailedMessageHandler
from observability.adapters.inbound.workers.persist_logs_consumer import PersistLogsConsumer
from observability.adapters.inbound.workers.received_message_reader import ReceivedMessageReader
from observability.adapters.inbound.workers.retry_queues import (
    declare_retry_queues,
)
from observability.application.commands.persist_logs.persist_logs_use_case import (
    PersistLogsUseCase,
)
from observability.application.errors.storage_unavailable_error import StorageUnavailableError

pytestmark = pytest.mark.integration

RETRY_DELAY = 2


@dataclass
class RunningWorker:
    store: InMemoryLogStore
    consumer: PersistLogsConsumer


async def until(condition: Callable[[], Awaitable[bool]], seconds: float = 20) -> None:
    async with asyncio.timeout(seconds):
        while not await condition():  # noqa: ASYNC110 - it polls the state of an external system
            await asyncio.sleep(0.1)


async def messages_in(channel: AbstractChannel, name: str) -> int:
    # A robust channel returns the queue it already knows, with the count of its first declaration,
    # so the queue is asked again.
    queue = await channel.declare_queue(name, passive=True)
    return int((await queue.declare()).message_count)


async def publish_to_the_queue(channel: AbstractChannel, body: bytes) -> None:
    exchange = await channel.get_exchange(EXCHANGE_NAME, ensure=False)
    await exchange.publish(
        Message(body, headers={"messageId": MESSAGE_ID}, delivery_mode=DeliveryMode.PERSISTENT),
        routing_key=LOGS.routing_key,
    )


@pytest.fixture
async def worker(
    provisioning_url: str, channel: AbstractChannel, execution_channel: AbstractChannel
) -> AsyncIterator[RunningWorker]:
    """A consumer with the execution account, on a topology that the provisioner declared."""

    async def declare(declaring_channel: AbstractChannel) -> None:
        await declare_topology(declaring_channel)
        await declare_retry_queues(declaring_channel, [RETRY_DELAY])

    await provision_topology(provisioning_url, declare)
    for name in (LOGS.queue_name, LOGS.dead_letter_queue_name, LOGS.retry_queue_name(RETRY_DELAY)):
        await (await channel.declare_queue(name, passive=True)).purge()
    store = InMemoryLogStore()
    await execution_channel.set_qos(prefetch_count=5)
    consumer = PersistLogsConsumer(
        queue=await execution_channel.get_queue(LOGS.queue_name, ensure=False),
        reader=ReceivedMessageReader(),
        use_case=PersistLogsUseCase(store.unit_of_work),
        failures=FailedMessageHandler(
            await execution_channel.get_exchange(EXCHANGE_NAME, ensure=False),
            LOGS,
            [RETRY_DELAY],
            5,
        ),
    )
    await consumer.start()
    yield RunningWorker(store, consumer)
    await consumer.stop()


async def test_execution_account_without_permission_to_create(
    worker: RunningWorker, channel: AbstractChannel
) -> None:
    await publish_to_the_queue(channel, make_message_body())

    async def stored() -> bool:
        return UUID(MESSAGE_ID) in worker.store.batches

    await until(stored)
    await until(lambda: _is(messages_in(channel, LOGS.queue_name), 0))


async def _is(awaitable: Awaitable[int], expected: int) -> bool:
    return await awaitable == expected


async def test_the_database_is_back_when_the_message_returns(
    worker: RunningWorker, channel: AbstractChannel
) -> None:
    worker.store.error = StorageUnavailableError("down")
    worker.store.fails_once = True
    await publish_to_the_queue(channel, make_message_body())

    async def stored() -> bool:
        return UUID(MESSAGE_ID) in worker.store.batches

    await until(stored, seconds=30)
    assert await messages_in(channel, LOGS.dead_letter_queue_name) == 0


async def test_a_message_that_always_fails_ends_in_the_dead_letter_queue(
    worker: RunningWorker, channel: AbstractChannel
) -> None:
    worker.store.error = StorageUnavailableError("down")

    await publish_to_the_queue(channel, make_message_body())

    await until(lambda: _is(messages_in(channel, LOGS.dead_letter_queue_name), 1), seconds=40)
    assert worker.store.batches == {}


async def test_the_provisioning_account_cannot_be_used(
    provisioning_url: str, execution_url: str
) -> None:
    environment = {
        **os.environ,
        "APP_RABBITMQ_URL": execution_url,
        "APP_RABBITMQ_PROVISIONING_URL": provisioning_url.replace(
            PROVISIONER.password, "wrong-password"
        ),
        "APP_DATABASE_URL": "postgresql+asyncpg://nobody@localhost:1/observability",
    }
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "observability.worker_bootstrap",
        env=environment,
        stderr=asyncio.subprocess.PIPE,
    )

    _, error_output = await asyncio.wait_for(process.communicate(), timeout=60)

    assert process.returncode != 0
    assert b"Could not declare the topology" in error_output
