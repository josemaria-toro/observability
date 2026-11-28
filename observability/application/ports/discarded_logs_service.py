"""Port to record the logs that were discarded."""

from collections.abc import Mapping
from typing import Protocol

from observability.domain.enums.discard_reason import DiscardReason


class DiscardedLogsService(Protocol):
    """Records how many logs of a batch were discarded and why."""

    def record(self, discarded: Mapping[DiscardReason, int]) -> None:
        """Record the discarded logs of a batch.

        It only receives reasons and counts: never the content of a log or the origin IP.

        Args:
            discarded: The number of discarded logs of each reason.
        """
