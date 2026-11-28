"""Service that ignores the discarded logs."""

from collections.abc import Mapping

from observability.domain.enums.discard_reason import DiscardReason


class NullDiscardedLogsService:
    """Does not record anything: it is used when the registration is disabled."""

    def record(self, discarded: Mapping[DiscardReason, int]) -> None:
        """Ignore the discarded logs.

        Args:
            discarded: The number of discarded logs of each reason.
        """
