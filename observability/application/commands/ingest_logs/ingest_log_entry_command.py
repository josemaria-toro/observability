"""A log of a batch, as it was received and before it is validated."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class IngestLogEntryCommand:
    """The fields of a received log. The use case decides whether the log is valid."""

    timestamp: datetime | None
    level: str
    message: str
    trace_id: str | None
    span_id: str | None
    parent_span_id: str | None
    attributes: Mapping[str, str]
    size_bytes: int
