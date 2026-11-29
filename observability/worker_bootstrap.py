"""Composition root of the worker: wires the adapters to the use case and runs the consumer."""

import asyncio
import logging
import signal
from collections.abc import Sequence

from aio_pika import connect_robust
from aio_pika.abc import AbstractChannel
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from observability.adapters.common.messaging.entities import LOGS
from observability.adapters.common.messaging.rabbit_mq_topology import (
    EXCHANGE_NAME,
    declare_topology,
)
from observability.adapters.common.messaging.topology_not_declared_error import (
    TopologyNotDeclaredError,
)
from observability.adapters.common.messaging.topology_provisioner import provision_topology
from observability.adapters.inbound.workers.failed_message_handler import FailedMessageHandler
from observability.adapters.inbound.workers.persist_logs_consumer import PersistLogsConsumer
from observability.adapters.inbound.workers.received_message_reader import ReceivedMessageReader
from observability.adapters.inbound.workers.retry_queues import declare_retry_queues
from observability.adapters.outbound.persistence.database_engine import (
    create_database_engine,
    create_session_factory,
)
from observability.adapters.outbound.persistence.sql_alchemy_unit_of_work import (
    SqlAlchemyUnitOfWork,
)
from observability.application.commands.persist_logs.persist_logs_use_case import (
    PersistLogsUseCase,
)
from observability.settings_error_message import describe_settings_error
from observability.worker_settings import WorkerSettings

_logger = logging.getLogger(__name__)


async def build_consumers(
    channel: AbstractChannel,
    session_factory: async_sessionmaker[AsyncSession],
    delays: Sequence[int],
    timeout_seconds: float,
) -> dict[str, PersistLogsConsumer]:
    """Build the consumer of every entity that the worker stores, by the name of the entity.

    Adding an entity is adding its consumer here, next to its value in `ENTITIES`. The consumers
    share the channel, so they share its prefetch, and the retry delays are the same for all.

    Args:
        channel: A channel of the execution account, with confirms and returns that raise.
        session_factory: Creates the sessions of the database.
        delays: The delay of each retry, in seconds.
        timeout_seconds: How long to wait for the confirmation of a republication.

    Returns:
        The consumer of each entity. Only logs are stored for now.
    """
    exchange = await channel.get_exchange(EXCHANGE_NAME, ensure=False)
    return {
        LOGS.name: PersistLogsConsumer(
            queue=await channel.get_queue(LOGS.queue_name, ensure=False),
            reader=ReceivedMessageReader(),
            use_case=PersistLogsUseCase(lambda: SqlAlchemyUnitOfWork(session_factory)),
            failures=FailedMessageHandler(exchange, LOGS, delays, timeout_seconds),
        )
    }


async def serve(settings: WorkerSettings) -> None:
    """Run the worker until it receives a termination signal.

    Args:
        settings: The configuration of the worker.
    """
    delays = settings.persistence_retry_delays_seconds
    prefetch = settings.persistence_prefetch_count

    async def declare(channel: AbstractChannel) -> None:
        await declare_topology(channel)
        await declare_retry_queues(channel, delays)

    # The topology is declared with the provisioning account, which is closed afterwards: from
    # here on the worker runs with the execution account, which cannot create anything.
    await provision_topology(settings.rabbitmq_provisioning_url.get_secret_value(), declare)
    connection = await connect_robust(settings.rabbitmq_url.get_secret_value())
    channel = await connection.channel(publisher_confirms=True, on_return_raises=True)
    await channel.set_qos(prefetch_count=prefetch)
    engine = create_database_engine(settings.database_url.get_secret_value(), pool_size=prefetch)
    session_factory = create_session_factory(engine)
    consumers = await build_consumers(
        channel, session_factory, delays, settings.ingestion_publish_timeout_seconds
    )

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signal_number in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signal_number, stop.set)

    for consumer in consumers.values():
        await consumer.start()
    _logger.info("Worker consuming %s with %s attempts of retry", ", ".join(consumers), len(delays))
    await stop.wait()
    _logger.info("Termination signal: finishing the messages in progress")
    for consumer in consumers.values():
        await consumer.stop()
    await engine.dispose()
    await connection.close()


def main() -> None:
    """Start the worker, with the configuration of the environment."""
    logging.basicConfig(level=logging.INFO)
    try:
        settings = WorkerSettings()
    except ValidationError as error:
        raise SystemExit(describe_settings_error(error)) from None
    try:
        asyncio.run(serve(settings))
    except TopologyNotDeclaredError as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
