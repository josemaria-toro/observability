"""The reasons for which a log is discarded."""

from enum import StrEnum


class DiscardReason(StrEnum):
    """Why a log of a batch was not processed."""

    INVALID_TIMESTAMP = "invalid_timestamp"
    INVALID_LEVEL = "invalid_level"
    MISSING_MESSAGE = "missing_message"
    INVALID_TRACE_ID = "invalid_trace_id"
    INVALID_SPAN_ID = "invalid_span_id"
    INVALID_PARENT_SPAN_ID = "invalid_parent_span_id"
    PARENT_SPAN_WITHOUT_SPAN = "parent_span_without_span"
    OVERSIZED_LOG = "oversized_log"
    CONFLICTING_ATTRIBUTES = "conflicting_attributes"
