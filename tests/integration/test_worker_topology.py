"""Integration tests of the retry queues on a real RabbitMQ."""

from collections.abc import Awaitable, Callable

import pytest
from aio_pika import Message
from aio_pika.abc import AbstractChannel

from observability.adapters.common.messaging.entities import LOGS
from observability.adapters.common.messaging.entity_topology import EntityTopology
from observability.adapters.common.messaging.rabbit_mq_topology import (
    EXCHANGE_NAME,
    declare_topology,
)
from observability.adapters.common.messaging.topology_not_declared_error import (
    TopologyNotDeclaredError,
)
from observability.adapters.common.messaging.topology_provisioner import provision_topology
from observability.adapters.inbound.workers.retry_queues import (
    declare_retry_queues,
)

pytestmark = pytest.mark.integration


def worker_topology(delays: list[int]) -> Callable[[AbstractChannel], Awaitable[None]]:
    async def declare(channel: AbstractChannel) -> None:
        await declare_topology(channel)
        await declare_retry_queues(channel, delays)

    return declare


async def test_a_delay_is_changed(provisioning_url: str, channel: AbstractChannel) -> None:
    await provision_topology(provisioning_url, worker_topology([10, 60, 600]))

    # The same worker starts again with another delay: it must not fail, and the old queue stays.
    await provision_topology(provisioning_url, worker_topology([10, 30, 600]))

    for delay in (10, 30, 60, 600):
        await channel.declare_queue(LOGS.retry_queue_name(delay), passive=True)


async def test_the_same_delays_can_be_declared_again(provisioning_url: str) -> None:
    await provision_topology(provisioning_url, worker_topology([10, 60, 600]))
    await provision_topology(provisioning_url, worker_topology([10, 60, 600]))


async def test_a_retry_queue_cannot_be_declared_with_another_delay(
    provisioning_url: str,
) -> None:
    # This is why the delay is in the name: the same name with another delay conflicts.
    await provision_topology(provisioning_url, worker_topology([45]))

    async def conflicting(channel: AbstractChannel) -> None:
        await channel.declare_queue(
            LOGS.retry_queue_name(45),
            durable=True,
            arguments={"x-message-ttl": 1000},
        )

    with pytest.raises(TopologyNotDeclaredError):
        await provision_topology(provisioning_url, conflicting)


async def test_two_entities_have_their_own_queues_in_the_same_exchange(
    provisioning_url: str, channel: AbstractChannel
) -> None:
    errors = EntityTopology("errors")
    entities = [LOGS, errors]

    async def declare(declaring_channel: AbstractChannel) -> None:
        await declare_topology(declaring_channel, entities)
        await declare_retry_queues(declaring_channel, [10], entities)

    await provision_topology(provisioning_url, declare)

    for topology in entities:
        for name in (
            topology.queue_name,
            topology.dead_letter_queue_name,
            topology.retry_queue_name(10),
        ):
            await (await channel.declare_queue(name, passive=True)).purge()
    exchange = await channel.get_exchange(EXCHANGE_NAME, ensure=False)
    await exchange.publish(Message(b"an error"), routing_key=errors.routing_key)
    await exchange.publish(Message(b"a dead one"), routing_key=errors.dead_letter_routing_key)

    counts = {}
    for name in (errors.queue_name, errors.dead_letter_queue_name, LOGS.queue_name):
        queue = await channel.declare_queue(name, passive=True)
        counts[name] = (await queue.declare()).message_count
    assert counts == {
        errors.queue_name: 1,
        errors.dead_letter_queue_name: 1,
        LOGS.queue_name: 0,
    }
