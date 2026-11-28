"""The retry queues of the worker: one for each delay, with the delay in its name."""

from collections.abc import Sequence

from aio_pika.abc import AbstractChannel

from observability.adapters.common.messaging.rabbit_mq_topology import (
    EXCHANGE_NAME,
    QUEUE_NAME,
    ROUTING_KEY,
)


def retry_queue_name(delay_seconds: int) -> str:
    """Return the name of the retry queue of a delay, such as `persist-logs-retry-10s`."""
    return f"{QUEUE_NAME}-retry-{delay_seconds}s"


def retry_routing_key(delay_seconds: int) -> str:
    """Return the routing key that leads to the retry queue of a delay."""
    return f"logs.retry.{delay_seconds}s"


async def declare_retry_queues(channel: AbstractChannel, delays_seconds: Sequence[int]) -> None:
    """Declare one retry queue for each delay, and bind it to the exchange `ingestion`.

    A message waits in the queue for its delay, and then the broker sends it back to
    `persist-logs`. The delay is an argument of the queue, and a different argument makes a
    redeclaration fail, so it goes in the name: changing a delay creates a new queue and never
    conflicts with the old one, which keeps returning its messages until an operator removes it.

    Args:
        channel: A channel of the provisioning account.
        delays_seconds: The configured delays. A repeated delay uses the same queue.
    """
    for delay in sorted(set(delays_seconds)):
        queue = await channel.declare_queue(
            retry_queue_name(delay),
            durable=True,
            arguments={
                "x-message-ttl": delay * 1000,
                "x-dead-letter-exchange": EXCHANGE_NAME,
                "x-dead-letter-routing-key": ROUTING_KEY,
            },
        )
        await queue.bind(EXCHANGE_NAME, routing_key=retry_routing_key(delay))
