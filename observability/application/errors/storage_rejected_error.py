"""Error raised when the storage rejects the data of a batch."""

from observability.application.errors.application_error import ApplicationError


class StorageRejectedError(ApplicationError):
    """The storage rejected the data, so trying again with the same data cannot work."""

    def __init__(self, detail: str) -> None:
        """Create the error.

        Args:
            detail: What went wrong, for whoever operates the platform. It never holds log content.
        """
        super().__init__(f"The storage rejected the batch: {detail}")
