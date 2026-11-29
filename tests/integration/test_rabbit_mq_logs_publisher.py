"""Integration tests of the broker installation file and of the publisher, on a real RabbitMQ."""

import json

import pytest
from aio_pika import DeliveryMode, ExchangeType, Message
from aio_pika.abc import AbstractChannel
from support import BILLING, make_log

from observability.adapters.common.messaging.entities import LOGS
from observability.adapters.common.messaging.rabbit_mq_topology import (
    EXCHANGE_NAME,
    declare_topology,
)
from observability.adapters.outbound.messaging.rabbit_mq_logs_publisher import (
    RabbitMqLogsPublisher,
)
from observability.application.errors.logs_not_published_error import LogsNotPublishedError

pytestmark = pytest.mark.integration


async def test_the_installation_file_creates_the_virtual_host_the_exchange_and_the_queue(
    channel: AbstractChannel,
) -> None:
    # A passive declaration fails if the exchange or the queue does not exist.
    await channel.declare_exchange(EXCHANGE_NAME, ExchangeType.DIRECT, passive=True)
    await channel.declare_queue(LOGS.queue_name, passive=True)


async def test_the_installation_file_binds_the_queue_to_the_exchange(
    channel: AbstractChannel,
) -> None:
    exchange = await channel.declare_exchange(EXCHANGE_NAME, ExchangeType.DIRECT, passive=True)
    queue = await channel.declare_queue(LOGS.queue_name, passive=True)
    await queue.purge()

    await exchange.publish(Message(b"probe"), routing_key=LOGS.routing_key)

    message = await queue.get(timeout=5)
    assert message.body == b"probe"
    await message.ack()


async def test_the_declaration_of_the_adapter_is_compatible_with_the_installation_file(
    channel: AbstractChannel,
) -> None:
    await declare_topology(channel)
    await declare_topology(channel)


async def test_a_published_batch_reaches_the_queue(
    channel: AbstractChannel, execution_channel: AbstractChannel
) -> None:
    await declare_topology(channel)
    queue = await channel.declare_queue(LOGS.queue_name, passive=True)
    await queue.purge()
    # The publisher uses the execution account, which cannot declare anything.
    exchange = await execution_channel.get_exchange(EXCHANGE_NAME, ensure=False)
    publisher = RabbitMqLogsPublisher(exchange=exchange, topology=LOGS, timeout_seconds=5)

    await publisher.publish(BILLING, "198.51.100.20", [make_log()])

    message = await queue.get(timeout=5)
    body = json.loads(message.body)
    assert message.delivery_mode is DeliveryMode.PERSISTENT
    assert body["application"] == "billing"
    assert body["originIp"] == "198.51.100.20"
    assert body["logs"][0]["message"] == "payment delayed"
    await message.ack()


async def test_an_unroutable_message_counts_as_not_published(channel: AbstractChannel) -> None:
    unbound = await channel.declare_exchange(
        "unbound-for-tests", ExchangeType.DIRECT, durable=False, auto_delete=True
    )
    publisher = RabbitMqLogsPublisher(exchange=unbound, topology=LOGS, timeout_seconds=5)

    with pytest.raises(LogsNotPublishedError):
        await publisher.publish(BILLING, None, [make_log()])


async def test_a_closed_channel_counts_as_not_published(channel: AbstractChannel) -> None:
    exchange = await declare_topology(channel)
    publisher = RabbitMqLogsPublisher(exchange=exchange, topology=LOGS, timeout_seconds=5)
    await channel.close()

    with pytest.raises(LogsNotPublishedError):
        await publisher.publish(BILLING, None, [make_log()])
