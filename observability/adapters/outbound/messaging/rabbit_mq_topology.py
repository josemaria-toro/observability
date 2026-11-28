"""The topology of the broker for the ingestion of logs, declared in one place.

The same virtual host, exchange, queue and binding are in `deploy/rabbitmq/definitions.json`.
Declaring is idempotent while the attributes match, so the file and this module do not fight.
"""

from aio_pika import ExchangeType
from aio_pika.abc import AbstractChannel, AbstractExchange

VIRTUAL_HOST = "observability"
EXCHANGE_NAME = "ingestion"
QUEUE_NAME = "persist-logs"
ROUTING_KEY = "logs.received"


async def declare_topology(channel: AbstractChannel) -> AbstractExchange:
    """Declare the durable exchange and queue and bind them, if they do not exist yet.

    Args:
        channel: A channel of the virtual host `observability`.

    Returns:
        The exchange where the logs are published.
    """
    exchange = await channel.declare_exchange(EXCHANGE_NAME, ExchangeType.DIRECT, durable=True)
    queue = await channel.declare_queue(QUEUE_NAME, durable=True)
    await queue.bind(exchange, routing_key=ROUTING_KEY)
    return exchange
