"""Error raised when a message cannot be turned into a command."""


class UnreadableMessageError(Exception):
    """The message cannot be read, so no retry can make it work."""

    def __init__(self, detail: str) -> None:
        """Create the error.

        Args:
            detail: What is wrong with the message. It never holds the content of a log.
        """
        super().__init__(f"The message cannot be read: {detail}")
