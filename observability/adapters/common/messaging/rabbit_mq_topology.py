"""The topology of the broker for the ingestion of logs, declared in one place.

The same virtual host, exchanges, queues and bindings are in `deploy/rabbitmq/definitions.json`.
Declaring is idempotent while the attributes match, so the file and this module do not fight.
"""

from aio_pika import ExchangeType
from aio_pika.abc import AbstractChannel, AbstractExchange

VIRTUAL_HOST = "observability"
EXCHANGE_NAME = "ingestion"
QUEUE_NAME = "persist-logs"
ROUTING_KEY = "logs.received"
DEAD_LETTER_QUEUE_NAME = "persist-logs-dlq"
DEAD_LETTER_ROUTING_KEY = "logs.dead"


async def declare_topology(channel: AbstractChannel) -> AbstractExchange:
    """Declare the durable exchange and queues and bind them, if they do not exist yet.

    Args:
        channel: A channel of the virtual host `observability`.

    Returns:
        The exchange where the logs are published.
    """
    exchange = await channel.declare_exchange(EXCHANGE_NAME, ExchangeType.DIRECT, durable=True)
    queue = await channel.declare_queue(QUEUE_NAME, durable=True)
    await queue.bind(exchange, routing_key=ROUTING_KEY)
    dead_letters = await channel.declare_queue(DEAD_LETTER_QUEUE_NAME, durable=True)
    await dead_letters.bind(exchange, routing_key=DEAD_LETTER_ROUTING_KEY)
    return exchange
