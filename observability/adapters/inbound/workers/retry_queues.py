"""The retry queues of the worker: one for each delay of each entity, with the delay in its name."""

from collections.abc import Sequence

from aio_pika.abc import AbstractChannel

from observability.adapters.common.messaging.entities import ENTITIES
from observability.adapters.common.messaging.entity_topology import EntityTopology
from observability.adapters.common.messaging.rabbit_mq_topology import EXCHANGE_NAME


async def declare_retry_queues(
    channel: AbstractChannel,
    delays_seconds: Sequence[int],
    topologies: Sequence[EntityTopology] = ENTITIES,
) -> None:
    """Declare one retry queue for each delay of each entity, and bind it to the exchange.

    A message waits in the queue for its delay, and then the broker sends it back to the main queue
    of its entity. The delay and the destination are arguments of the queue, and a different
    argument makes a redeclaration fail, so the delay goes in the name: changing a delay creates a
    new queue and never conflicts with the old one, which keeps returning its messages until an
    operator removes it. A retry queue returns to one main queue only, so each entity has its own.

    Args:
        channel: A channel of the provisioning account.
        delays_seconds: The configured delays, the same for every entity. A repeated delay uses the
            same queue.
        topologies: The entities to declare; all of the platform when it is not given.
    """
    for topology in topologies:
        for delay in sorted(set(delays_seconds)):
            queue = await channel.declare_queue(
                topology.retry_queue_name(delay),
                durable=True,
                arguments={
                    "x-message-ttl": delay * 1000,
                    "x-dead-letter-exchange": EXCHANGE_NAME,
                    "x-dead-letter-routing-key": topology.routing_key,
                },
            )
            await queue.bind(EXCHANGE_NAME, routing_key=topology.retry_routing_key(delay))
