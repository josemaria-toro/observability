"""End-to-end test: the platform runs as a process, receives a gRPC batch and publishes it."""

import json

import grpc
import pytest
from aio_pika.abc import AbstractChannel
from support import make_entry, make_request

from observability.adapters.common.messaging.rabbit_mq_topology import QUEUE_NAME
from observability.adapters.inbound.grpc.log_ingestion_servicer import SERVICE_NAME
from observability.ingestion.v1.log_ingestion_pb2 import IngestLogsRequest, IngestLogsResponse

pytestmark = pytest.mark.e2e

METHOD = f"/{SERVICE_NAME}/IngestLogs"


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
