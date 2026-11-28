"""Error raised when the broker does not confirm the publication of the logs."""

from observability.application.errors.application_error import ApplicationError


class LogsNotPublishedError(ApplicationError):
    """The broker did not confirm the publication of the logs of a batch."""

    def __init__(self, detail: str) -> None:
        """Create the error.

        Args:
            detail: What went wrong, for whoever operates the platform.
        """
        super().__init__(f"The logs were not published: {detail}")
