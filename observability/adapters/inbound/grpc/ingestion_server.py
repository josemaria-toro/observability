"""Builds the gRPC server of the ingestion API, with the service of every entity."""

from collections.abc import Callable, Sequence
from typing import Any

import grpc
from google.protobuf.message import DecodeError, Message

from observability.adapters.inbound.grpc.ingestion_service_binding import IngestionServiceBinding


def request_deserializer(request_class: type[Message]) -> Callable[[bytes], Message | None]:
    """Build the function that reads the requests of a call.

    By default gRPC answers `INTERNAL` when it cannot decode a request. Returning None lets the
    servicer answer `INVALID_ARGUMENT` instead.

    Args:
        request_class: The class of the request of the call.

    Returns:
        A function that returns the request, or None when the bytes cannot be decoded.
    """

    def deserialize(data: bytes) -> Message | None:
        request = request_class()
        try:
            request.ParseFromString(data)
        except DecodeError:
            return None
        return request

    return deserialize


def create_server(
    bindings: Sequence[IngestionServiceBinding], max_request_bytes: int
) -> grpc.aio.Server:
    """Create the gRPC server with the service of every entity registered.

    The calls of a service are registered together. Two bindings of one service are two calls of it.

    Args:
        bindings: The call of every entity that the server serves.
        max_request_bytes: Maximum size of a request; a bigger one gets `RESOURCE_EXHAUSTED`.

    Returns:
        The server, not started and with no port yet.
    """
    server = grpc.aio.server(options=[("grpc.max_receive_message_length", max_request_bytes)])
    calls: dict[str, dict[str, grpc.RpcMethodHandler[Any, Any]]] = {}
    for binding in bindings:
        calls.setdefault(binding.service_name, {})[binding.rpc_name] = (
            grpc.unary_unary_rpc_method_handler(
                binding.handler,
                request_deserializer=request_deserializer(binding.request_class),
                response_serializer=binding.response_class.SerializeToString,
            )
        )
    server.add_generic_rpc_handlers(
        tuple(
            grpc.method_handlers_generic_handler(service_name, handlers)
            for service_name, handlers in calls.items()
        )
    )
    return server
