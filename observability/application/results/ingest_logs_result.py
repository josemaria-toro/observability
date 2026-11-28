"""Result of ingesting a batch of logs."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class IngestLogsResult:
    """How many logs of the batch were processed correctly and how many were not."""

    processed_count: int
    failed_count: int
