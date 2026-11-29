"""Composition root: wires the adapters to the use case and runs the ingestion server."""

import asyncio
import logging
import signal

from aio_pika import connect_robust
from pydantic import ValidationError

from observability.adapters.common.messaging.entities import LOGS
from observability.adapters.common.messaging.rabbit_mq_topology import (
    EXCHANGE_NAME,
    declare_topology,
)
from observability.adapters.common.messaging.topology_not_declared_error import (
    TopologyNotDeclaredError,
)
from observability.adapters.common.messaging.topology_provisioner import provision_topology
from observability.adapters.inbound.grpc.ingestion_server import create_server
from observability.adapters.inbound.grpc.ingestion_service_binding import IngestionServiceBinding
from observability.adapters.inbound.grpc.log_ingestion_servicer import LogIngestionServicer
from observability.adapters.inbound.grpc.origin_ip_resolver import OriginIpResolver
from observability.adapters.outbound.discarded_logs.logging_discarded_logs_service import (
    LoggingDiscardedLogsService,
)
from observability.adapters.outbound.discarded_logs.null_discarded_logs_service import (
    NullDiscardedLogsService,
)
from observability.adapters.outbound.messaging.rabbit_mq_logs_publisher import (
    RabbitMqLogsPublisher,
)
from observability.application.commands.ingest_logs.ingest_logs_use_case import IngestLogsUseCase
from observability.application.ports.discarded_logs_service import DiscardedLogsService
from observability.settings import Settings
from observability.settings_error_message import describe_settings_error

_logger = logging.getLogger(__name__)
_SHUTDOWN_GRACE_SECONDS = 5


def build_bindings(
    use_case: IngestLogsUseCase, resolver: OriginIpResolver
) -> dict[str, IngestionServiceBinding]:
    """Build the call of every entity that the server serves, by the name of the entity.

    Adding an entity is adding its call here, next to its value in `ENTITIES`.

    Args:
        use_case: The use case that ingests a batch of logs.
        resolver: Resolves the IP address that a request came from.

    Returns:
        The call of each entity. Only logs are ingested for now.
    """
    return {LOGS.name: LogIngestionServicer(use_case, resolver).binding()}


async def serve(settings: Settings) -> None:
    """Run the ingestion server until it receives a termination signal.

    Args:
        settings: The configuration of the platform.
    """
    # The topology is declared with the provisioning account, which is closed afterwards: from
    # here on the platform runs with the execution account, which cannot create anything.
    await provision_topology(
        settings.rabbitmq_provisioning_url.get_secret_value(), declare_topology
    )
    connection = await connect_robust(settings.rabbitmq_url.get_secret_value())
    # Confirms tell when the broker has the message; raising returns reject unroutable messages.
    channel = await connection.channel(publisher_confirms=True, on_return_raises=True)
    exchange = await channel.get_exchange(EXCHANGE_NAME, ensure=False)
    discarded_logs: DiscardedLogsService = (
        LoggingDiscardedLogsService()
        if settings.ingestion_record_discarded_logs
        else NullDiscardedLogsService()
    )
    use_case = IngestLogsUseCase(
        publisher=RabbitMqLogsPublisher(exchange, LOGS, settings.ingestion_publish_timeout_seconds),
        discarded_logs=discarded_logs,
        max_logs_per_batch=settings.ingestion_max_logs_per_batch,
        max_log_bytes=settings.ingestion_max_log_bytes,
    )
    resolver = OriginIpResolver(
        behind_proxy=settings.ingestion_behind_proxy,
        header=settings.ingestion_client_ip_header,
        trusted_proxies=settings.ingestion_trusted_proxies,
    )
    server = create_server(
        list(build_bindings(use_case, resolver).values()), settings.ingestion_max_request_bytes
    )
    # The server has no TLS: it is meant to be terminated by a proxy or a load balancer in front.
    server.add_insecure_port(settings.ingestion_listen_address)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signal_number in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signal_number, stop.set)

    await server.start()
    _logger.info("Log ingestion listening on %s", settings.ingestion_listen_address)
    await stop.wait()
    await server.stop(grace=_SHUTDOWN_GRACE_SECONDS)
    await connection.close()


def main() -> None:
    """Start the ingestion server, with the configuration of the environment."""
    logging.basicConfig(level=logging.INFO)
    try:
        settings = Settings()
    except ValidationError as error:
        raise SystemExit(describe_settings_error(error)) from None
    try:
        asyncio.run(serve(settings))
    except TopologyNotDeclaredError as error:
        raise SystemExit(str(error)) from error
