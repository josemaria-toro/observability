"""Unit tests of the declaration of the retry queues, with a fake channel."""

from typing import Any

from observability.adapters.common.messaging.entities import LOGS
from observability.adapters.common.messaging.entity_topology import EntityTopology
from observability.adapters.inbound.workers.retry_queues import (
    declare_retry_queues,
)


class FakeQueue:
    def __init__(self, name: str, bindings: list[tuple[str, str]]) -> None:
        self.name = name
        self._bindings = bindings

    async def bind(self, exchange: str, routing_key: str) -> None:
        self._bindings.append((self.name, f"{exchange}:{routing_key}"))


class FakeChannel:
    def __init__(self) -> None:
        self.queues: dict[str, dict[str, Any]] = {}
        self.bindings: list[tuple[str, str]] = []

    async def declare_queue(self, name: str, **options: Any) -> FakeQueue:
        self.queues[name] = options
        return FakeQueue(name, self.bindings)


async def test_one_queue_is_created_for_each_delay() -> None:
    channel = FakeChannel()

    await declare_retry_queues(channel, [10, 60, 600])  # type: ignore[arg-type]

    assert set(channel.queues) == {
        "persist-logs-retry-10s",
        "persist-logs-retry-60s",
        "persist-logs-retry-600s",
    }


async def test_a_retry_queue_expires_its_messages_and_sends_them_back() -> None:
    channel = FakeChannel()

    await declare_retry_queues(channel, [60])  # type: ignore[arg-type]

    options = channel.queues["persist-logs-retry-60s"]
    assert options["durable"] is True
    assert options["arguments"] == {
        "x-message-ttl": 60_000,
        "x-dead-letter-exchange": "ingestion",
        "x-dead-letter-routing-key": "logs.received",
    }
    assert channel.bindings == [("persist-logs-retry-60s", "ingestion:logs.retry.60s")]


async def test_a_repeated_delay_uses_the_same_queue() -> None:
    channel = FakeChannel()

    await declare_retry_queues(channel, [10, 10, 60])  # type: ignore[arg-type]

    assert sorted(channel.queues) == ["persist-logs-retry-10s", "persist-logs-retry-60s"]


def test_the_delay_is_in_the_name_of_the_queue() -> None:
    assert LOGS.retry_queue_name(600) == "persist-logs-retry-600s"


async def test_every_entity_has_its_own_retry_queues_that_return_to_its_own_queue() -> None:
    channel = FakeChannel()
    errors = EntityTopology("errors")

    await declare_retry_queues(channel, [10], [LOGS, errors])  # type: ignore[arg-type]

    assert set(channel.queues) == {"persist-logs-retry-10s", "persist-errors-retry-10s"}
    assert channel.queues["persist-logs-retry-10s"]["arguments"]["x-dead-letter-routing-key"] == (
        "logs.received"
    )
    assert (
        channel.queues["persist-errors-retry-10s"]["arguments"]["x-dead-letter-routing-key"]
        == "errors.received"
    )
    assert ("persist-errors-retry-10s", "ingestion:errors.retry.10s") in channel.bindings
