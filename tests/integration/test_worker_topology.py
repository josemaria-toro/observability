"""Integration tests of the retry queues on a real RabbitMQ."""

from collections.abc import Awaitable, Callable

import pytest
from aio_pika.abc import AbstractChannel

from observability.adapters.common.messaging.rabbit_mq_topology import declare_topology
from observability.adapters.common.messaging.topology_not_declared_error import (
    TopologyNotDeclaredError,
)
from observability.adapters.common.messaging.topology_provisioner import provision_topology
from observability.adapters.inbound.workers.retry_queues import (
    declare_retry_queues,
    retry_queue_name,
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
        await channel.declare_queue(retry_queue_name(delay), passive=True)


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
            retry_queue_name(45),
            durable=True,
            arguments={"x-message-ttl": 1000},
        )

    with pytest.raises(TopologyNotDeclaredError):
        await provision_topology(provisioning_url, conflicting)
