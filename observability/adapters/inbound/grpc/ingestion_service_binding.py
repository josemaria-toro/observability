"""What the server needs to serve one call of the ingestion of an entity."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from google.protobuf.message import Message


@dataclass(frozen=True, slots=True)
class IngestionServiceBinding:
    """A call of the ingestion API: its service, its name, its handler and its two messages."""

    service_name: str
    rpc_name: str
    handler: Callable[[Any, Any], Awaitable[Any]]
    request_class: type[Message]
    response_class: type[Message]
