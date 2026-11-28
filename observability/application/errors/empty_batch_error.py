"""Error raised when a batch has no logs."""

from observability.application.errors.application_error import ApplicationError


class EmptyBatchError(ApplicationError):
    """The batch has no logs."""

    def __init__(self) -> None:
        """Create the error."""
        super().__init__("The batch has no logs")
