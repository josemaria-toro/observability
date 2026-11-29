"""Integration tests of the broker accounts of the ingestion API (requirement: broker accounts)."""

import pytest
from aio_pika.abc import AbstractChannel
from aio_pika.exceptions import AMQPError
from conftest import PROVISIONER
from support import BILLING, make_log

from observability.adapters.common.messaging.entities import LOGS
from observability.adapters.common.messaging.rabbit_mq_topology import (
    EXCHANGE_NAME,
    declare_topology,
)
from observability.adapters.common.messaging.topology_not_declared_error import (
    TopologyNotDeclaredError,
)
from observability.adapters.common.messaging.topology_provisioner import provision_topology
from observability.adapters.outbound.messaging.rabbit_mq_logs_publisher import (
    RabbitMqLogsPublisher,
)

pytestmark = pytest.mark.integration


async def test_execution_account_without_permission_to_create(
    provisioning_url: str, channel: AbstractChannel, execution_channel: AbstractChannel
) -> None:
    await provision_topology(provisioning_url, declare_topology)
    queue = await channel.declare_queue(LOGS.queue_name, passive=True)
    await queue.purge()
    exchange = await execution_channel.get_exchange(EXCHANGE_NAME, ensure=False)

    await RabbitMqLogsPublisher(exchange, LOGS, timeout_seconds=5).publish(
        BILLING, "198.51.100.20", [make_log()]
    )

    message = await queue.get(timeout=5)
    assert message.body
    await message.ack()


async def test_the_execution_account_cannot_create_queues(
    execution_channel: AbstractChannel,
) -> None:
    with pytest.raises(AMQPError):
        await execution_channel.declare_queue("created-by-the-execution-account")


async def test_the_provisioning_account_cannot_be_used(provisioning_url: str) -> None:
    wrong_url = provisioning_url.replace(PROVISIONER.password, "wrong-password")

    with pytest.raises(TopologyNotDeclaredError, match="Could not declare the topology"):
        await provision_topology(wrong_url, declare_topology)
