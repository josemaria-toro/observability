"""Unit tests of the publisher to RabbitMQ, with a fake exchange instead of a broker."""

import json
from pathlib import Path
from typing import Any

import pytest
from aio_pika import DeliveryMode, Message
from aio_pika.exceptions import AMQPError, ChannelInvalidStateError
from support import BILLING, make_log

from observability.adapters.common.messaging import rabbit_mq_topology
from observability.adapters.outbound.messaging.rabbit_mq_logs_publisher import (
    RabbitMqLogsPublisher,
)
from observability.application.errors.logs_not_published_error import LogsNotPublishedError
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)

DEFINITIONS = Path(__file__).parents[2] / "deploy" / "rabbitmq" / "definitions.json"


class FakeExchange:
    def __init__(self, error: BaseException | None = None) -> None:
        self.error = error
        self.published: list[tuple[Message, str, dict[str, Any]]] = []

    async def publish(self, message: Message, routing_key: str, **options: Any) -> None:
        if self.error is not None:
            raise self.error
        self.published.append((message, routing_key, options))


def make_publisher(exchange: FakeExchange) -> RabbitMqLogsPublisher:
    return RabbitMqLogsPublisher(exchange=exchange, timeout_seconds=5)  # type: ignore[arg-type]


async def publish(exchange: FakeExchange, context: ApplicationContextValueObject = BILLING) -> None:
    await make_publisher(exchange).publish(context, "198.51.100.20", [make_log()])


async def test_the_logs_are_published_in_one_persistent_mandatory_message() -> None:
    exchange = FakeExchange()

    await publish(exchange)

    ((message, routing_key, options),) = exchange.published
    assert routing_key == "logs.received"
    assert options == {"mandatory": True, "timeout": 5}
    assert message.delivery_mode is DeliveryMode.PERSISTENT
    assert json.loads(message.body)["originIp"] == "198.51.100.20"


async def test_the_message_carries_the_mandatory_headers() -> None:
    exchange = FakeExchange()

    await publish(exchange)

    headers = exchange.published[0][0].headers
    assert set(headers) == {"messageId", "correlationId", "timestamp", "type", "schemaVersion"}
    assert headers["type"] == "logs.received"
    assert headers["schemaVersion"] == 1


@pytest.mark.parametrize(
    "error",
    [
        AMQPError("refused"),
        ChannelInvalidStateError("closed"),
        TimeoutError(),
        ConnectionResetError(),
    ],
)
async def test_the_broker_does_not_confirm_the_publication(error: BaseException) -> None:
    with pytest.raises(LogsNotPublishedError):
        await publish(FakeExchange(error))


def test_the_topology_of_the_adapter_matches_the_definitions_file() -> None:
    definitions = json.loads(DEFINITIONS.read_text(encoding="utf-8"))
    vhost = rabbit_mq_topology.VIRTUAL_HOST

    assert [item["name"] for item in definitions["vhosts"]] == [vhost]
    (exchange,) = definitions["exchanges"]
    assert (exchange["name"], exchange["vhost"], exchange["type"], exchange["durable"]) == (
        rabbit_mq_topology.EXCHANGE_NAME,
        vhost,
        "direct",
        True,
    )
    queues = {(item["name"], item["vhost"], item["durable"]) for item in definitions["queues"]}
    assert queues == {
        (rabbit_mq_topology.QUEUE_NAME, vhost, True),
        (rabbit_mq_topology.DEAD_LETTER_QUEUE_NAME, vhost, True),
    }
    bindings = {
        (item["source"], item["destination"], item["routing_key"])
        for item in definitions["bindings"]
    }
    assert bindings == {
        (
            rabbit_mq_topology.EXCHANGE_NAME,
            rabbit_mq_topology.QUEUE_NAME,
            rabbit_mq_topology.ROUTING_KEY,
        ),
        (
            rabbit_mq_topology.EXCHANGE_NAME,
            rabbit_mq_topology.DEAD_LETTER_QUEUE_NAME,
            rabbit_mq_topology.DEAD_LETTER_ROUTING_KEY,
        ),
    }


def test_the_definitions_file_holds_no_users_or_permissions() -> None:
    definitions = json.loads(DEFINITIONS.read_text(encoding="utf-8"))

    assert not {"users", "permissions", "policies"} & set(definitions)
