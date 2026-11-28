"""The trace identifiers of a log, following the W3C Trace Context format."""

import re
from dataclasses import dataclass

from observability.domain.enums.discard_reason import DiscardReason
from observability.domain.errors.invalid_log_error import InvalidLogError

_TRACE_ID = re.compile(r"[0-9a-f]{32}")
_SPAN_ID = re.compile(r"[0-9a-f]{16}")


def _is_valid(value: str, pattern: re.Pattern[str]) -> bool:
    """Tell whether a value has the format of the identifier and is not made only of zeros."""
    return pattern.fullmatch(value) is not None and value.strip("0") != ""


@dataclass(frozen=True, slots=True)
class TraceContextValueObject:
    """Identifiers that relate a log to a trace and to a span of that trace."""

    trace_id: str | None
    span_id: str | None
    parent_span_id: str | None

    @classmethod
    def create(
        cls, trace_id: str | None, span_id: str | None, parent_span_id: str | None
    ) -> TraceContextValueObject:
        """Create the identifiers of a log.

        Args:
            trace_id: 32 lowercase hexadecimal characters, or None.
            span_id: 16 lowercase hexadecimal characters, or None.
            parent_span_id: 16 lowercase hexadecimal characters, or None. It needs a span id.

        Returns:
            The valid identifiers.

        Raises:
            InvalidLogError: An identifier is malformed, or there is a parent span without a span.
        """
        if trace_id is not None and not _is_valid(trace_id, _TRACE_ID):
            raise InvalidLogError(DiscardReason.INVALID_TRACE_ID)
        if span_id is not None and not _is_valid(span_id, _SPAN_ID):
            raise InvalidLogError(DiscardReason.INVALID_SPAN_ID)
        if parent_span_id is not None and not _is_valid(parent_span_id, _SPAN_ID):
            raise InvalidLogError(DiscardReason.INVALID_PARENT_SPAN_ID)
        if parent_span_id is not None and span_id is None:
            raise InvalidLogError(DiscardReason.PARENT_SPAN_WITHOUT_SPAN)
        return cls(trace_id=trace_id, span_id=span_id, parent_span_id=parent_span_id)
