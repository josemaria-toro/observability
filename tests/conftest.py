"""Fixtures of the integration and e2e tests: a real RabbitMQ with the definitions imported."""

from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from aio_pika import connect_robust
from aio_pika.abc import AbstractChannel, AbstractRobustConnection
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import LogMessageWaitStrategy

DEFINITIONS = Path(__file__).parents[1] / "deploy" / "rabbitmq" / "definitions.json"
DEFINITIONS_IN_CONTAINER = "/etc/rabbitmq/definitions.json"


def _run(container: DockerContainer, command: list[str]) -> None:
    result = container.exec(command)
    assert result.exit_code == 0, result.output


@pytest.fixture(scope="session")
def broker_url() -> Iterator[str]:
    """Start RabbitMQ, import the installation file and give the service user access to it."""
    container = (
        DockerContainer("rabbitmq:4")
        .with_exposed_ports(5672)
        .with_volume_mapping(DEFINITIONS, DEFINITIONS_IN_CONTAINER, "ro")
        .waiting_for(LogMessageWaitStrategy("Server startup complete"))
    )
    with container:
        _run(container, ["rabbitmqctl", "import_definitions", DEFINITIONS_IN_CONTAINER])
        # The file has no users or permissions: the test user gets access to the virtual host here.
        _run(
            container,
            ["rabbitmqctl", "set_permissions", "-p", "observability", "guest", ".*", ".*", ".*"],
        )
        host = container.get_container_host_ip()
        port = container.get_exposed_port(5672)
        yield f"amqp://guest:guest@{host}:{port}/observability"


@pytest.fixture
async def connection(broker_url: str) -> AsyncIterator[AbstractRobustConnection]:
    """Open a connection to the virtual host of the platform."""
    connection = await connect_robust(broker_url)
    yield connection
    await connection.close()


@pytest.fixture
async def channel(connection: AbstractRobustConnection) -> AsyncIterator[AbstractChannel]:
    """Open a channel like the platform does: publisher confirms, and returns that raise."""
    channel = await connection.channel(publisher_confirms=True, on_return_raises=True)
    yield channel
    if not channel.is_closed:
        await channel.close()
