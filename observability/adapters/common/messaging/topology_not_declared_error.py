"""Error raised when the provisioning account cannot declare the topology of the broker."""


class TopologyNotDeclaredError(Exception):
    """The topology of the broker could not be declared at startup."""

    def __init__(self, detail: str) -> None:
        """Create the error.

        Args:
            detail: What went wrong, for whoever operates the platform.
        """
        super().__init__(f"Could not declare the topology of the broker: {detail}")
