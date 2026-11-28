"""Error raised when a batch has more logs than the maximum."""

from observability.application.errors.application_error import ApplicationError


class TooManyLogsError(ApplicationError):
    """The batch has more logs than the configured maximum."""

    def __init__(self, received: int, maximum: int) -> None:
        """Create the error.

        Args:
            received: Number of logs of the batch.
            maximum: Maximum number of logs of a batch.
        """
        super().__init__(f"The batch has {received} logs and the maximum is {maximum}")
        self.received = received
        self.maximum = maximum
