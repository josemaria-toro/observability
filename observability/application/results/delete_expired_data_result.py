"""Result of deleting the data that exceeded the retention."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DeleteExpiredDataResult:
    """How many logs and how many batches were deleted."""

    deleted_logs: int
    deleted_batches: int
