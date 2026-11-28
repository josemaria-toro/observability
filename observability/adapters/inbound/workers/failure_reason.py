"""Why a message was retried or sent to the dead-letter queue."""

from enum import StrEnum


class FailureReason(StrEnum):
    """The value goes in the header `failureReason` of the message, so an operator can read it."""

    UNREADABLE = "unreadable"
    STORAGE_REJECTED = "storage_rejected"
    STORAGE_UNAVAILABLE = "storage_unavailable"
    UNEXPECTED = "unexpected"
    RETRIES_EXHAUSTED = "retries_exhausted"
