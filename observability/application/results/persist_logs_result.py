"""Result of persisting a batch of logs."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PersistLogsResult:
    """Whether the batch was stored now, or it had been stored before."""

    stored: bool
