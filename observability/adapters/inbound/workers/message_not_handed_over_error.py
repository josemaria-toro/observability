"""Error raised when a failed message cannot be republished."""


class MessageNotHandedOverError(Exception):
    """A failed message could not be handed over to a retry queue or to the dead-letter queue."""

    def __init__(self, detail: str) -> None:
        """Create the error.

        Args:
            detail: What went wrong, for whoever operates the platform.
        """
        super().__init__(f"The message could not be handed over: {detail}")
