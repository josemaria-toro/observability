"""Unit tests of the consumer: what is stored, retried, dead-lettered or left in the queue."""

import asyncio
import json
from typing import Any
from uuid import UUID

import pytest
from fakes import (
    FakeIncomingMessage,
    FakeQueue,
    InMemoryLogStore,
    RecordingExchange,
)
from support import MESSAGE_ID, make_message_body

from observability.adapters.common.messaging.entities import LOGS
from observability.adapters.inbound.workers.failed_message_handler import FailedMessageHandler
from observability.adapters.inbound.workers.persist_logs_consumer import PersistLogsConsumer
from observability.adapters.inbound.workers.received_message_reader import ReceivedMessageReader
from observability.application.commands.persist_logs.persist_logs_use_case import (
    PersistLogsUseCase,
)
from observability.application.errors.storage_rejected_error import StorageRejectedError
from observability.application.errors.storage_unavailable_error import StorageUnavailableError

HEADERS = {"messageId": MESSAGE_ID}


class Worker:
    def __init__(self, store: InMemoryLogStore, exchange: RecordingExchange) -> None:
        self.store = store
        self.exchange = exchange
        self.queue = FakeQueue()
        self.consumer = PersistLogsConsumer(
            queue=self.queue,  # type: ignore[arg-type]
            reader=ReceivedMessageReader(),
            use_case=PersistLogsUseCase(store.unit_of_work),
            failures=FailedMessageHandler(exchange, LOGS, [10, 60, 600], 5),  # type: ignore[arg-type]
            handover_pause_seconds=0,
        )

    async def handle(self, message: FakeIncomingMessage) -> None:
        await self.consumer.handle(message)  # type: ignore[arg-type]


def make_worker(
    error: BaseException | None = None, exchange_error: BaseException | None = None
) -> Worker:
    return Worker(InMemoryLogStore(error=error), RecordingExchange(exchange_error))


def valid(headers: dict[str, Any] | None = None) -> FakeIncomingMessage:
    return FakeIncomingMessage(make_message_body(), HEADERS if headers is None else headers)


def published_keys(worker: Worker) -> list[str]:
    return [key for _, key, _ in worker.exchange.published]


async def test_store_the_logs_of_a_message() -> None:
    worker = make_worker()
    message = valid()

    await worker.handle(message)

    assert len(worker.store.batches[UUID(MESSAGE_ID)].logs) == 1
    assert message.acked
    assert worker.exchange.published == []


async def test_a_message_is_delivered_twice() -> None:
    worker = make_worker()
    first, second = valid(), valid()

    await worker.handle(first)
    await worker.handle(second)

    assert len(worker.store.batches) == 1
    assert first.acked
    assert second.acked
    assert worker.exchange.published == []


async def test_message_that_is_not_json() -> None:
    worker = make_worker()
    message = FakeIncomingMessage(b"this is not json", HEADERS)

    await worker.handle(message)

    assert published_keys(worker) == ["logs.dead"]
    assert worker.exchange.published[0][0].headers["failureReason"] == "unreadable"
    assert worker.store.batches == {}
    assert message.acked


async def test_message_with_an_unsupported_schema_version() -> None:
    worker = make_worker()
    message = FakeIncomingMessage(make_message_body(schemaVersion=99), HEADERS)

    await worker.handle(message)

    assert published_keys(worker) == ["logs.dead"]
    assert worker.store.batches == {}
    assert message.acked


async def test_message_with_an_invalid_log() -> None:
    worker = make_worker()
    content = json.loads(make_message_body())
    content["logs"][0]["level"] = "VERBOSE"
    message = FakeIncomingMessage(json.dumps(content).encode(), HEADERS)

    await worker.handle(message)

    assert published_keys(worker) == ["logs.dead"]
    assert worker.store.batches == {}
    assert message.acked


async def test_the_database_is_unavailable_at_the_first_attempt() -> None:
    worker = make_worker(error=StorageUnavailableError("down"))
    message = valid()

    await worker.handle(message)

    assert published_keys(worker) == ["logs.retry.10s"]
    assert worker.exchange.published[0][0].headers["attempt"] == 1
    assert message.acked
    assert worker.store.batches == {}


async def test_the_last_attempt_fails() -> None:
    worker = make_worker(error=StorageUnavailableError("down"))
    message = valid({**HEADERS, "attempt": 3})

    await worker.handle(message)

    assert published_keys(worker) == ["logs.dead"]
    assert worker.exchange.published[0][0].headers["failureReason"] == "retries_exhausted"
    assert message.acked


async def test_the_database_rejects_the_data() -> None:
    worker = make_worker(error=StorageRejectedError("bad data"))
    message = valid()

    await worker.handle(message)

    assert published_keys(worker) == ["logs.dead"]
    assert worker.exchange.published[0][0].headers["attempt"] == 0
    assert message.acked


async def test_an_unexpected_error_is_retried() -> None:
    worker = make_worker(error=RuntimeError("a bug"))
    message = valid()

    await worker.handle(message)

    assert published_keys(worker) == ["logs.retry.10s"]
    assert worker.exchange.published[0][0].headers["failureReason"] == "unexpected"
    assert message.acked


async def test_the_broker_refuses_the_republication() -> None:
    worker = make_worker(
        error=StorageUnavailableError("down"), exchange_error=TimeoutError("no confirmation")
    )
    message = valid()

    await worker.handle(message)

    assert not message.acked
    assert message.nacked_with_requeue is True


async def test_the_worker_stops_before_the_storage_is_committed() -> None:
    worker = make_worker()
    started = asyncio.Event()
    never = asyncio.Event()

    async def hang(command: Any) -> None:
        started.set()
        await never.wait()

    worker.consumer._use_case.handle = hang  # type: ignore[method-assign, assignment]
    message = valid()

    task = asyncio.create_task(worker.handle(message))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert not message.acked
    assert message.nacked_with_requeue is None
    assert worker.store.batches == {}


async def test_termination_signal_while_processing() -> None:
    worker = make_worker()
    await worker.consumer.start()
    started = asyncio.Event()
    release = asyncio.Event()
    real_handle = worker.consumer._use_case.handle

    async def slow(command: Any) -> Any:
        started.set()
        await release.wait()
        return await real_handle(command)

    worker.consumer._use_case.handle = slow  # type: ignore[method-assign, assignment]
    message = valid()

    processing = asyncio.create_task(worker.handle(message))
    await started.wait()
    stopping = asyncio.create_task(worker.consumer.stop())
    await asyncio.sleep(0)

    assert worker.queue.cancelled == ["consumer-1"]
    assert not stopping.done()

    release.set()
    await asyncio.wait_for(asyncio.gather(processing, stopping), timeout=1)
    assert message.acked
    assert len(worker.store.batches) == 1


async def test_stopping_an_idle_worker_returns_at_once() -> None:
    worker = make_worker()
    await worker.consumer.start()

    await asyncio.wait_for(worker.consumer.stop(), timeout=1)

    assert worker.queue.cancelled == ["consumer-1"]
