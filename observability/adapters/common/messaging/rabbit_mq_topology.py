"""The topology of the broker for the ingestion, declared in one place.

The same virtual host, exchange, queues and bindings of the logs are in
`deploy/rabbitmq/definitions.json`. Declaring is idempotent while the attributes match, so the file
and this module do not fight.
"""

from collections.abc import Sequence

from aio_pika import ExchangeType
from aio_pika.abc import AbstractChannel, AbstractExchange

from observability.adapters.common.messaging.entities import ENTITIES
from observability.adapters.common.messaging.entity_topology import EntityTopology

VIRTUAL_HOST = "observability"
EXCHANGE_NAME = "ingestion"


async def declare_topology(
    channel: AbstractChannel, topologies: Sequence[EntityTopology] = ENTITIES
) -> AbstractExchange:
    """Declare the durable exchange, and the queues of every entity, if they do not exist yet.

    Each entity has its main queue and its dead-letter queue, both bound to the exchange. The retry
    queues depend on the configuration, so the worker declares them.

    Args:
        channel: A channel of the virtual host `observability`.
        topologies: The entities to declare; all of the platform when it is not given.

    Returns:
        The exchange where the messages are published.
    """
    exchange = await channel.declare_exchange(EXCHANGE_NAME, ExchangeType.DIRECT, durable=True)
    for topology in topologies:
        queue = await channel.declare_queue(topology.queue_name, durable=True)
        await queue.bind(exchange, routing_key=topology.routing_key)
        dead_letters = await channel.declare_queue(topology.dead_letter_queue_name, durable=True)
        await dead_letters.bind(exchange, routing_key=topology.dead_letter_routing_key)
    return exchange
