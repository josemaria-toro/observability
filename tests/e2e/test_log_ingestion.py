"""End-to-end test: the platform runs as a process, receives a gRPC batch and publishes it."""

import asyncio
import json
import os
import signal
import socket
import sys
from collections.abc import AsyncIterator

import grpc
import pytest
from aio_pika.abc import AbstractChannel
from support import make_entry, make_request

from observability.adapters.common.messaging.rabbit_mq_topology import QUEUE_NAME
from observability.adapters.inbound.grpc.log_ingestion_server import SERVICE_NAME
from observability.ingestion.v1.log_ingestion_pb2 import IngestLogsRequest, IngestLogsResponse

pytestmark = pytest.mark.e2e

METHOD = f"/{SERVICE_NAME}/IngestLogs"


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


@pytest.fixture
async def platform(provisioning_url: str, execution_url: str) -> AsyncIterator[str]:
    """Start the platform with its two broker accounts, and stop it with SIGTERM at the end."""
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
        process.send_signal(signal.SIGTERM)
        returncode = await asyncio.wait_for(process.wait(), timeout=20)
        assert returncode == 0, "the platform must stop cleanly on SIGTERM"


async def test_a_batch_sent_through_grpc_reaches_the_queue(
    platform: str, channel: AbstractChannel
) -> None:
    queue = await channel.declare_queue(QUEUE_NAME, passive=True)
    await queue.purge()
    request = make_request(make_entry(), make_entry(level="VERBOSE"), make_entry())

    async with grpc.aio.insecure_channel(platform) as grpc_channel:
        call = grpc_channel.unary_unary(
            METHOD,
            request_serializer=IngestLogsRequest.SerializeToString,
            response_deserializer=IngestLogsResponse.FromString,
        )
        response = await call(request)

    assert (response.processed_count, response.failed_count) == (2, 1)
    message = await queue.get(timeout=10)
    body = json.loads(message.body)
    assert body["application"] == "billing"
    assert body["originIp"] == "127.0.0.1"
    assert len(body["logs"]) == 2
    await message.ack()
