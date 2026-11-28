"""A log that meets the rules of a valid log."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from observability.domain.enums.discard_reason import DiscardReason
from observability.domain.enums.log_level import LogLevel
from observability.domain.errors.invalid_log_error import InvalidLogError
from observability.domain.value_objects.trace_context_value_object import TraceContextValueObject


@dataclass(frozen=True, slots=True)
class LogEntryValueObject:
    """A valid log: a moment in UTC, a level, a message, trace identifiers and attributes."""

    timestamp: datetime
    level: LogLevel
    message: str
    trace_context: TraceContextValueObject
    attributes: Mapping[str, str]

    @classmethod
    def create(
        cls,
        timestamp: datetime | None,
        level: str,
        message: str,
        trace_id: str | None,
        span_id: str | None,
        parent_span_id: str | None,
        attributes: Mapping[str, str],
    ) -> LogEntryValueObject:
        """Create a log, checking the rules of a valid log.

        Args:
            timestamp: Moment of the log, in UTC. A moment in the future is valid.
            level: One of the names of `LogLevel`.
            message: Text of the log. It cannot be empty.
            trace_id: Trace identifier, or None.
            span_id: Span identifier, or None.
            parent_span_id: Identifier of the parent span, or None.
            attributes: Text keys with text values, kept unchanged.

        Returns:
            The valid log.

        Raises:
            InvalidLogError: The log breaks a rule; its reason says which one.
        """
        if timestamp is None or timestamp.utcoffset() != timedelta(0):
            raise InvalidLogError(DiscardReason.INVALID_TIMESTAMP)
        try:
            parsed_level = LogLevel(level)
        except ValueError:
            raise InvalidLogError(DiscardReason.INVALID_LEVEL) from None
        if message == "":
            raise InvalidLogError(DiscardReason.MISSING_MESSAGE)
        trace_context = TraceContextValueObject.create(trace_id, span_id, parent_span_id)
        return cls(
            timestamp=timestamp.astimezone(UTC),
            level=parsed_level,
            message=message,
            trace_context=trace_context,
            attributes=dict(attributes),
        )
