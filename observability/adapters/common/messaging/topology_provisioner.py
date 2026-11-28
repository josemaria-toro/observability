"""Declares the topology of the broker with the provisioning account."""

from collections.abc import Awaitable, Callable

from aio_pika import connect
from aio_pika.abc import AbstractChannel
from aio_pika.exceptions import AMQPError

from observability.adapters.common.messaging.topology_not_declared_error import (
    TopologyNotDeclaredError,
)


async def provision_topology(
    url: str, declare: Callable[[AbstractChannel], Awaitable[object]]
) -> None:
    """Connect with the provisioning account, declare the topology and close the connection.

    The platform needs permission to create queues only here, at startup. After it, it runs with an
    execution account that cannot create anything.

    Args:
        url: The AMQP URL of the provisioning account, with the virtual host.
        declare: The function that declares what the process needs on a channel.

    Raises:
        TopologyNotDeclaredError: The connection or the declaration failed.
    """
    try:
        connection = await connect(url)
        async with connection:
            channel = await connection.channel()
            await declare(channel)
    except (AMQPError, OSError, TimeoutError) as error:
        raise TopologyNotDeclaredError(type(error).__name__) from error
