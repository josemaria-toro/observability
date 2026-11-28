"""Service that records the discarded logs in the logs of the platform."""

import logging
from collections.abc import Mapping

from observability.domain.enums.discard_reason import DiscardReason

_logger = logging.getLogger(__name__)


class LoggingDiscardedLogsService:
    """Writes one entry per batch with the number of discarded logs of each reason."""

    def record(self, discarded: Mapping[DiscardReason, int]) -> None:
        """Record the discarded logs of a batch.

        It never writes the content of a log or the origin IP, because they may hold personal data.

        Args:
            discarded: The number of discarded logs of each reason.
        """
        by_reason = {reason.value: count for reason, count in discarded.items()}
        _logger.warning(
            "Logs of a batch were discarded",
            extra={"discardedLogs": by_reason, "totalDiscarded": sum(by_reason.values())},
        )
