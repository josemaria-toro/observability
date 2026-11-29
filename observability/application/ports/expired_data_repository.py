"""Port to delete the data that exceeded the retention."""

from datetime import datetime
from typing import Protocol


class ExpiredDataRepository(Protocol):
    """Deletes rows by the moment they were stored, each call in a transaction of its own."""

    async def delete_batches_before(self, cutoff: datetime, limit: int) -> int:
        """Delete the oldest batches that were stored before the cutoff.

        Args:
            cutoff: Only batches stored strictly before this moment are deleted.
            limit: The most rows that this call deletes.

        Returns:
            How many batches it deleted.

        Raises:
            StorageUnavailableError: The database failed for a reason that can pass.
            StorageRejectedError: The database rejected the operation.
        """
        ...

    async def delete_logs_before(self, cutoff: datetime, limit: int) -> int:
        """Delete the oldest logs that were stored before the cutoff.

        Args:
            cutoff: Only logs stored strictly before this moment are deleted.
            limit: The most rows that this call deletes.

        Returns:
            How many logs it deleted.

        Raises:
            StorageUnavailableError: The database failed for a reason that can pass.
            StorageRejectedError: The database rejected the operation.
        """
        ...
