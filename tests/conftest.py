"""Fixtures of the integration and e2e tests: a real RabbitMQ with its accounts and topology."""

import asyncio
import os
import signal
import socket
import subprocess
import sys
import time
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from pathlib import Path

import grpc
import pytest
from aio_pika import connect_robust
from aio_pika.abc import AbstractChannel, AbstractRobustConnection
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import LogMessageWaitStrategy

from observability.adapters.common.messaging.rabbit_mq_topology import QUEUE_NAME

DEFINITIONS = Path(__file__).parents[1] / "deploy" / "rabbitmq" / "definitions.json"
DEFINITIONS_IN_CONTAINER = "/etc/rabbitmq/definitions.json"
VIRTUAL_HOST = "observability"
ROOT = Path(__file__).parents[1]
GRANTS = ROOT / "deploy" / "postgres" / "grants.sql"
GRANTS_IN_CONTAINER = "/grants.sql"
RETENTION_GRANTS = ROOT / "deploy" / "postgres" / "retention_grants.sql"
RETENTION_GRANTS_IN_CONTAINER = "/retention_grants.sql"
DATABASE_NAME = "observability"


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


MIGRATOR = BrokerAccount("migrator", "migrator-test-only")
WORKER = BrokerAccount("worker", "worker-test-only")
UNGRANTED = BrokerAccount("ungranted", "ungranted-test-only")
RETENTION = BrokerAccount("retention", "retention-test-only")
ADMINISTRATOR_PASSWORD = "administrator-test-only"  # noqa: S105 - exists only in the test container


@dataclass(frozen=True)
class Database:
    """Where the PostgreSQL of the tests listens."""

    host: str
    port: int

    def url(self, account: BrokerAccount) -> str:
        """Return the URL of an account, with the driver of the platform."""
        return (
            f"postgresql+asyncpg://{account.user}:{account.password}"
            f"@{self.host}:{self.port}/{DATABASE_NAME}"
        )


def _psql(container: DockerContainer, user: str, *arguments: str) -> None:
    # Inside the container the local socket trusts every user, so no password is needed.
    _run(container, ["psql", "-U", user, "-v", "ON_ERROR_STOP=1", *arguments])


def _wait_for_the_server(container: DockerContainer, seconds: float = 60) -> None:
    """Wait until PostgreSQL accepts TCP connections.

    The image starts a temporary server to initialize the database, and it only listens on a
    local socket. Only the final server listens on TCP, so that is the one this waits for.
    """
    deadline = time.monotonic() + seconds
    while container.exec(["pg_isready", "-h", "127.0.0.1", "-U", "postgres"]).exit_code != 0:
        assert time.monotonic() < deadline, "PostgreSQL did not accept connections in time"
        time.sleep(0.5)


@pytest.fixture(scope="session")
def database() -> Iterator[Database]:
    """Start PostgreSQL, apply the migrations as the migration account, and then the grants.

    The migration account owns the tables. The `worker` role receives only the grants of its file,
    the `retention` role only the ones of its own, and the `ungranted` role never receives any.
    """
    container = (
        DockerContainer("postgres:17")
        .with_exposed_ports(5432)
        .with_env("POSTGRES_PASSWORD", ADMINISTRATOR_PASSWORD)
        .with_volume_mapping(GRANTS, GRANTS_IN_CONTAINER, "ro")
        .with_volume_mapping(RETENTION_GRANTS, RETENTION_GRANTS_IN_CONTAINER, "ro")
    )
    with container:
        _wait_for_the_server(container)
        for account in (MIGRATOR, WORKER, UNGRANTED, RETENTION):
            _psql(
                container,
                "postgres",
                "-c",
                f"CREATE ROLE {account.user} LOGIN PASSWORD '{account.password}'",
            )
        _psql(container, "postgres", "-c", f"CREATE DATABASE {DATABASE_NAME} OWNER {MIGRATOR.user}")
        found = Database(container.get_container_host_ip(), int(container.get_exposed_port(5432)))
        run_alembic(found.url(MIGRATOR), "upgrade", "head")
        _psql(
            container,
            MIGRATOR.user,
            "-d",
            DATABASE_NAME,
            "-v",
            f"execution_role={WORKER.user}",
            "-f",
            GRANTS_IN_CONTAINER,
        )
        _psql(
            container,
            MIGRATOR.user,
            "-d",
            DATABASE_NAME,
            "-v",
            f"retention_role={RETENTION.user}",
            "-f",
            RETENTION_GRANTS_IN_CONTAINER,
        )
        yield found


def run_alembic(migration_url: str, *arguments: str) -> None:
    """Run Alembic as the migration account, the way an operator would."""
    environment = {**os.environ, "APP_DATABASE_MIGRATION_URL": migration_url}
    result = subprocess.run(  # noqa: S603 - fixed command, with no input from outside
        [sys.executable, "-m", "alembic", *arguments],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


async def _stop(process: asyncio.subprocess.Process, name: str) -> None:
    if process.returncode is None:
        process.send_signal(signal.SIGTERM)
    returncode = await asyncio.wait_for(process.wait(), timeout=30)
    assert returncode == 0, f"{name} must stop cleanly on SIGTERM"


@pytest.fixture
async def platform(provisioning_url: str, execution_url: str) -> AsyncIterator[str]:
    """Start the ingestion API with its two broker accounts, and stop it with SIGTERM at the end."""
    address = f"127.0.0.1:{_free_port()}"
    environment = {
        **os.environ,
        "APP_RABBITMQ_URL": execution_url,
        "APP_RABBITMQ_PROVISIONING_URL": provisioning_url,
        "APP_INGESTION_LISTEN_ADDRESS": address,
    }
    process = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "observability", env=environment
    )
    try:
        async with grpc.aio.insecure_channel(address) as probe:
            await asyncio.wait_for(probe.channel_ready(), timeout=30)
        yield address
    finally:
        await _stop(process, "the ingestion API")


@pytest.fixture
async def worker(
    provisioning_url: str, execution_url: str, database: Database, channel: AbstractChannel
) -> AsyncIterator[asyncio.subprocess.Process]:
    """Start the worker with its accounts, wait until it consumes, and stop it with SIGTERM."""
    environment = {
        **os.environ,
        "APP_RABBITMQ_URL": execution_url,
        "APP_RABBITMQ_PROVISIONING_URL": provisioning_url,
        "APP_DATABASE_URL": database.url(WORKER),
        "APP_PERSISTENCE_RETRY_DELAYS_SECONDS": "1,2",
    }
    process = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "observability.worker_bootstrap", env=environment
    )
    try:
        async with asyncio.timeout(60):
            while True:
                queue = await channel.declare_queue(QUEUE_NAME, passive=True)
                # A known queue comes with the count of its first declaration: ask again.
                if (await queue.declare()).consumer_count >= 1:
                    break
                await asyncio.sleep(0.2)
        yield process
    finally:
        await _stop(process, "the worker")
