"""Unit tests that every entity of the platform is served by the server and by the worker."""

from typing import Any

from fakes import FakeQueue, InMemoryDiscardedLogsService, InMemoryLogsPublisher, RecordingExchange

from observability import worker_bootstrap
from observability.adapters.common.messaging.entities import ENTITIES
from observability.adapters.inbound.grpc.origin_ip_resolver import OriginIpResolver
from observability.application.commands.ingest_logs.ingest_logs_use_case import IngestLogsUseCase
from observability.bootstrap import build_bindings


class FakeChannel:
    """A channel that records the queues that the worker asks for."""

    def __init__(self) -> None:
        self.queues: list[str] = []

    async def get_exchange(self, name: str, ensure: bool = True) -> RecordingExchange:
        return RecordingExchange()

    async def get_queue(self, name: str, ensure: bool = True) -> FakeQueue:
        self.queues.append(name)
        return FakeQueue()


async def build_consumers(channel: FakeChannel) -> dict[str, Any]:
    return await worker_bootstrap.build_consumers(
        channel,  # type: ignore[arg-type]
        None,  # type: ignore[arg-type]
        [10, 60, 600],
        5,
    )


def build_the_bindings() -> dict[str, Any]:
    use_case = IngestLogsUseCase(
        InMemoryLogsPublisher(), InMemoryDiscardedLogsService(), 100, 16384
    )
    resolver = OriginIpResolver(behind_proxy=False, header="x-forwarded-for", trusted_proxies=None)
    return build_bindings(use_case, resolver)


async def test_every_entity_has_a_call_in_the_server_and_a_consumer_in_the_worker() -> None:
    names = {topology.name for topology in ENTITIES}

    consumers = await build_consumers(FakeChannel())

    assert set(build_the_bindings()) == names
    assert set(consumers) == names


async def test_the_worker_consumes_the_queue_of_every_entity() -> None:
    channel = FakeChannel()

    await build_consumers(channel)

    assert sorted(channel.queues) == sorted(topology.queue_name for topology in ENTITIES)


async def test_every_consumer_starts_and_stops() -> None:
    channel = FakeChannel()
    consumers = await build_consumers(channel)

    for consumer in consumers.values():
        await consumer.start()
    for consumer in consumers.values():
        await consumer.stop()

    assert len(consumers) == len(ENTITIES)
