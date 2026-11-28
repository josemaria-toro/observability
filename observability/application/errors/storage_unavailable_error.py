"""Error raised when the storage fails for a reason that can pass."""

from observability.application.errors.application_error import ApplicationError


class StorageUnavailableError(ApplicationError):
    """The storage failed, and trying again later can work, as with a database that is down."""

    def __init__(self, detail: str) -> None:
        """Create the error.

        Args:
            detail: What went wrong, for whoever operates the platform. It never holds log content.
        """
        super().__init__(f"The storage is not available: {detail}")
