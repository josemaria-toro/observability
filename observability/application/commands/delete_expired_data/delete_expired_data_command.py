"""Command to delete the data that exceeded the retention."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class DeleteExpiredDataCommand:
    """The cutoff, fixed for the whole run, and the number of rows that a batch deletes at most."""

    cutoff: datetime
    batch_size: int
