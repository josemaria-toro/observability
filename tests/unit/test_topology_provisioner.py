"""Unit tests of the provisioning of the topology, with a fake connection."""

from typing import Any

import pytest
from aio_pika.exceptions import AMQPConnectionError

from observability.adapters.common.messaging import topology_provisioner
from observability.adapters.common.messaging.topology_not_declared_error import (
    TopologyNotDeclaredError,
)
from observability.adapters.common.messaging.topology_provisioner import provision_topology


class FakeConnection:
    def __init__(self) -> None:
        self.closed = False

    async def __aenter__(self) -> FakeConnection:
        return self

    async def __aexit__(self, *error: object) -> None:
        self.closed = True

    async def channel(self) -> str:
        return "the-channel"


async def test_the_topology_is_declared_and_the_connection_is_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = FakeConnection()

    async def connect(url: str) -> FakeConnection:
        assert url == "amqp://provisioner@broker/observability"
        return connection

    declared: list[Any] = []

    async def declare(channel: Any) -> None:
        declared.append(channel)

    monkeypatch.setattr(topology_provisioner, "connect", connect)

    await provision_topology("amqp://provisioner@broker/observability", declare)

    assert declared == ["the-channel"]
    assert connection.closed


@pytest.mark.parametrize("error", [AMQPConnectionError("refused"), OSError(), TimeoutError()])
async def test_a_failure_to_connect_stops_the_start(
    monkeypatch: pytest.MonkeyPatch, error: BaseException
) -> None:
    async def connect(url: str) -> FakeConnection:
        raise error

    async def declare(channel: Any) -> None:
        raise AssertionError("it must not declare anything")

    monkeypatch.setattr(topology_provisioner, "connect", connect)

    with pytest.raises(TopologyNotDeclaredError, match="Could not declare the topology"):
        await provision_topology("amqp://x@broker/observability", declare)
