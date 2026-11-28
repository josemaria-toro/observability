"""Data and builders shared by the tests of every level."""

import json
from datetime import UTC, datetime
from typing import Any

from observability.adapters.common.messaging.logs_received_message import LogsReceivedMessage
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject
from observability.ingestion.v1.log_ingestion_pb2 import IngestLogsRequest, LogEntry

BILLING = ApplicationContextValueObject("billing", "prod", "1.4.0", "node-1")
TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"
SPAN_ID = "00f067aa0ba902b7"


def make_log() -> LogEntryValueObject:
    """Build a valid log with trace identifiers and one attribute."""
    return LogEntryValueObject.create(
        timestamp=datetime(2026, 11, 28, 10, 0, tzinfo=UTC),
        level="WARN",
        message="payment delayed",
        trace_id=TRACE_ID,
        span_id=SPAN_ID,
        parent_span_id=None,
        attributes={"orderId": "1234"},
    )


def make_entry(level: str = "INFO", message: str = "payment accepted") -> LogEntry:
    """Build a log of the gRPC contract with a timestamp."""
    entry = LogEntry(level=level, message=message)
    entry.timestamp.FromDatetime(datetime(2026, 11, 28, 10, 0, tzinfo=UTC))
    return entry


def make_request(*entries: LogEntry) -> IngestLogsRequest:
    """Build a batch of the gRPC contract for the application `billing`."""
    return IngestLogsRequest(
        application="billing", environment="prod", version="1.4.0", host="node-1", logs=entries
    )


MESSAGE_ID = "3f2b8c1e-9d4a-4e6b-8a57-1c2d3e4f5a6b"


def make_message_body(**changes: Any) -> bytes:
    """Build the body of a valid message of the queue, with some fields changed."""
    content = json.loads(
        LogsReceivedMessage.from_batch(BILLING, "198.51.100.20", [make_log()]).model_dump_json(
            by_alias=True
        )
    )
    content.update(changes)
    return json.dumps(content).encode()
