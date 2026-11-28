"""Builds the gRPC server of the log ingestion API."""

import grpc
from google.protobuf.message import DecodeError

from observability.adapters.inbound.grpc.log_ingestion_servicer import LogIngestionServicer
from observability.ingestion.v1.log_ingestion_pb2 import IngestLogsRequest, IngestLogsResponse

SERVICE_NAME = "observability.ingestion.v1.LogIngestionService"


def deserialize_request(data: bytes) -> IngestLogsRequest | None:
    """Read a request, or return None when the bytes are not a batch of logs.

    By default gRPC answers `INTERNAL` when it cannot decode a request. Returning None lets the
    servicer answer `INVALID_ARGUMENT` instead.

    Args:
        data: The bytes of the request.

    Returns:
        The request, or None when it cannot be decoded.
    """
    request = IngestLogsRequest()
    try:
        request.ParseFromString(data)
    except DecodeError:
        return None
    return request


def create_server(servicer: LogIngestionServicer, max_request_bytes: int) -> grpc.aio.Server:
    """Create the gRPC server with the ingestion service registered.

    Args:
        servicer: The servicer that handles `IngestLogs`.
        max_request_bytes: Maximum size of a request; a bigger one gets `RESOURCE_EXHAUSTED`.

    Returns:
        The server, not started and with no port yet.
    """
    server = grpc.aio.server(options=[("grpc.max_receive_message_length", max_request_bytes)])
    handler = grpc.unary_unary_rpc_method_handler(
        servicer.ingest_logs,
        request_deserializer=deserialize_request,
        response_serializer=IngestLogsResponse.SerializeToString,
    )
    server.add_generic_rpc_handlers(
        (grpc.method_handlers_generic_handler(SERVICE_NAME, {"IngestLogs": handler}),)
    )
    return server
