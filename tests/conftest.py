"""Fixtures of the integration and e2e tests: a real RabbitMQ with its accounts and topology."""

from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from aio_pika import connect_robust
from aio_pika.abc import AbstractChannel, AbstractRobustConnection
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import LogMessageWaitStrategy

DEFINITIONS = Path(__file__).parents[1] / "deploy" / "rabbitmq" / "definitions.json"
DEFINITIONS_IN_CONTAINER = "/etc/rabbitmq/definitions.json"
VIRTUAL_HOST = "observability"


@dataclass(frozen=True)
class BrokerAccount:
    """A user of the broker; these credentials only exist in the container of the tests."""

    user: str
    password: str


ADMIN = BrokerAccount("guest", "guest")
PROVISIONER = BrokerAccount("provisioner", "provisioner-test-only")
EXECUTOR = BrokerAccount("executor", "executor-test-only")


@dataclass(frozen=True)
class Broker:
    """Where the broker of the tests listens."""

    host: str
    port: int

    def url(self, account: BrokerAccount) -> str:
        """Return the AMQP URL of an account, with the virtual host of the platform."""
        return f"amqp://{account.user}:{account.password}@{self.host}:{self.port}/{VIRTUAL_HOST}"


def _run(container: DockerContainer, command: list[str]) -> None:
    result = container.exec(command)
    assert result.exit_code == 0, result.output


def _grant(container: DockerContainer, account: BrokerAccount, permissions: list[str]) -> None:
    if account is not ADMIN:
        _run(container, ["rabbitmqctl", "add_user", account.user, account.password])
    _run(
        container,
        ["rabbitmqctl", "set_permissions", "-p", VIRTUAL_HOST, account.user, *permissions],
    )


@pytest.fixture(scope="session")
def broker() -> Iterator[Broker]:
    """Start RabbitMQ, import the installation file and create the accounts of the platform."""
    container = (
        DockerContainer("rabbitmq:4")
        .with_exposed_ports(5672)
        .with_volume_mapping(DEFINITIONS, DEFINITIONS_IN_CONTAINER, "ro")
        .waiting_for(LogMessageWaitStrategy("Server startup complete"))
    )
    with container:
        _run(container, ["rabbitmqctl", "import_definitions", DEFINITIONS_IN_CONTAINER])
        # The file has no users or permissions: the accounts are created here, as an operator would.
        # The permissions are the configure, write and read patterns of the virtual host.
        _grant(container, ADMIN, [".*", ".*", ".*"])
        _grant(container, PROVISIONER, [".*", ".*", ".*"])
        _grant(container, EXECUTOR, ["^$", "^ingestion$", "^persist-logs$"])
        yield Broker(container.get_container_host_ip(), int(container.get_exposed_port(5672)))


@pytest.fixture
def broker_url(broker: Broker) -> str:
    """The URL of an administrator, to prepare and to check what the platform does."""
    return broker.url(ADMIN)


@pytest.fixture
def provisioning_url(broker: Broker) -> str:
    """The URL of the account that declares the topology."""
    return broker.url(PROVISIONER)


@pytest.fixture
def execution_url(broker: Broker) -> str:
    """The URL of the account that publishes and consumes, and cannot create anything."""
    return broker.url(EXECUTOR)


@pytest.fixture
async def connection(broker_url: str) -> AsyncIterator[AbstractRobustConnection]:
    """Open an administrator connection to the virtual host of the platform."""
    connection = await connect_robust(broker_url)
    yield connection
    await connection.close()


@pytest.fixture
async def channel(connection: AbstractRobustConnection) -> AsyncIterator[AbstractChannel]:
    """Open an administrator channel like the platform does: confirms, and returns that raise."""
    channel = await connection.channel(publisher_confirms=True, on_return_raises=True)
    yield channel
    if not channel.is_closed:
        await channel.close()


@pytest.fixture
async def execution_channel(execution_url: str) -> AsyncIterator[AbstractChannel]:
    """Open a channel with the execution account, which cannot create queues or exchanges."""
    connection = await connect_robust(execution_url)
    channel = await connection.channel(publisher_confirms=True, on_return_raises=True)
    yield channel
    await connection.close()
