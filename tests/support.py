"""Data and builders shared by the tests of every level."""

from datetime import UTC, datetime

from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject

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
