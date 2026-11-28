"""Error raised when a log does not meet the rules of a valid log."""

from observability.domain.enums.discard_reason import DiscardReason
from observability.domain.errors.domain_error import DomainError


class InvalidLogError(DomainError):
    """A log is invalid, and the reason says why."""

    def __init__(self, reason: DiscardReason) -> None:
        """Create the error.

        Args:
            reason: Why the log is invalid.
        """
        super().__init__(f"The log is invalid: {reason.value}")
        self.reason = reason
