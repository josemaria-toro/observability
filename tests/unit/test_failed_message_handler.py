"""Unit tests of the retries and of the dead-letter queue, with a fake exchange."""

import pytest
from aio_pika import DeliveryMode
from aio_pika.exceptions import AMQPError
from fakes import FakeIncomingMessage, RecordingExchange

from observability.adapters.common.messaging.entities import LOGS
from observability.adapters.common.messaging.entity_topology import EntityTopology
from observability.adapters.inbound.workers.failed_message_handler import FailedMessageHandler
from observability.adapters.inbound.workers.failure_reason import FailureReason
from observability.adapters.inbound.workers.message_not_handed_over_error import (
    MessageNotHandedOverError,
)

DELAYS = [10, 60, 600]


def make_handler(exchange: RecordingExchange) -> FailedMessageHandler:
    return FailedMessageHandler(exchange, LOGS, DELAYS, timeout_seconds=5)  # type: ignore[arg-type]


async def retry(exchange: RecordingExchange, message: FakeIncomingMessage) -> None:
    await make_handler(exchange).retry(message, FailureReason.STORAGE_UNAVAILABLE)  # type: ignore[arg-type]


async def test_the_database_is_unavailable_at_the_first_attempt() -> None:
    exchange = RecordingExchange()

    await retry(exchange, FakeIncomingMessage(headers={"messageId": "abc"}))

    ((published, routing_key, options),) = exchange.published
    assert routing_key == "logs.retry.10s"
    assert published.headers["attempt"] == 1
    assert published.headers["failureReason"] == "storage_unavailable"
    assert published.headers["messageId"] == "abc"
    assert options == {"mandatory": True, "timeout": 5}


@pytest.mark.parametrize(
    ("attempt", "routing_key"), [(1, "logs.retry.60s"), (2, "logs.retry.600s")]
)
async def test_every_attempt_waits_for_its_own_delay(attempt: int, routing_key: str) -> None:
    exchange = RecordingExchange()

    await retry(exchange, FakeIncomingMessage(headers={"attempt": attempt}))

    assert exchange.published[0][1] == routing_key
    assert exchange.published[0][0].headers["attempt"] == attempt + 1


async def test_the_last_attempt_fails() -> None:
    exchange = RecordingExchange()

    await retry(exchange, FakeIncomingMessage(headers={"attempt": 3}))

    ((published, routing_key, _),) = exchange.published
    assert routing_key == "logs.dead"
    assert published.headers["failureReason"] == "retries_exhausted"
    assert published.headers["attempt"] == 3


async def test_the_database_rejects_the_data() -> None:
    exchange = RecordingExchange()

    await make_handler(exchange).dead_letter(  # type: ignore[arg-type]
        FakeIncomingMessage(), FailureReason.STORAGE_REJECTED
    )

    ((published, routing_key, _),) = exchange.published
    assert routing_key == "logs.dead"
    assert published.headers["failureReason"] == "storage_rejected"
    assert published.headers["attempt"] == 0


@pytest.mark.parametrize("error", [AMQPError("refused"), TimeoutError(), OSError()])
async def test_the_broker_refuses_the_republication(error: BaseException) -> None:
    with pytest.raises(MessageNotHandedOverError):
        await retry(RecordingExchange(error), FakeIncomingMessage())


async def test_the_body_is_kept_and_the_message_stays_persistent() -> None:
    exchange = RecordingExchange()

    await retry(exchange, FakeIncomingMessage(body=b'{"logs": []}'))

    published = exchange.published[0][0]
    assert published.body == b'{"logs": []}'
    assert published.delivery_mode is DeliveryMode.PERSISTENT


async def test_the_headers_of_the_broker_are_not_copied() -> None:
    exchange = RecordingExchange()
    message = FakeIncomingMessage(headers={"messageId": "abc", "x-death": [{"count": 1}]})

    await retry(exchange, message)

    assert "x-death" not in exchange.published[0][0].headers


@pytest.mark.parametrize("value", ["two", -1, None])
async def test_an_attempt_that_is_not_valid_counts_as_the_first(value: object) -> None:
    exchange = RecordingExchange()

    await retry(exchange, FakeIncomingMessage(headers={"attempt": value}))

    assert exchange.published[0][1] == "logs.retry.10s"


async def test_another_entity_uses_its_own_retry_and_dead_letter_keys() -> None:
    exchange = RecordingExchange()
    handler = FailedMessageHandler(
        exchange,  # type: ignore[arg-type]
        EntityTopology("errors"),
        DELAYS,
        timeout_seconds=5,
    )

    await handler.retry(FakeIncomingMessage(headers={}), FailureReason.STORAGE_UNAVAILABLE)  # type: ignore[arg-type]
    await handler.dead_letter(FakeIncomingMessage(headers={}), FailureReason.UNREADABLE)  # type: ignore[arg-type]

    assert [routing_key for _, routing_key, _ in exchange.published] == [
        "errors.retry.10s",
        "errors.dead",
    ]
