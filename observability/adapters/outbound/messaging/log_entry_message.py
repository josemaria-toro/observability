"""A log inside the message that is published to the broker."""

from datetime import datetime

from observability.adapters.common.json_model import JsonModel


class LogEntryMessage(JsonModel):
    """The fields of a valid log, as they travel to the consumers."""

    timestamp: datetime
    level: str
    message: str
    trace_id: str | None
    span_id: str | None
    parent_span_id: str | None
    attributes: dict[str, str]
