"""Port for the transaction that stores a batch."""

from types import TracebackType
from typing import Protocol, Self

from observability.application.ports.log_batches_repository import LogBatchesRepository


class UnitOfWork(Protocol):
    """One transaction: what is added is stored only if it is committed."""

    async def __aenter__(self) -> Self:
        """Start the transaction."""
        ...

    async def __aexit__(
        self,
        error_type: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """End the transaction, discarding what was not committed."""

    @property
    def log_batches(self) -> LogBatchesRepository:
        """The repository of the batches, which adds to this transaction."""
        ...

    async def commit(self) -> None:
        """Store what was added.

        Raises:
            StorageUnavailableError: The storage failed for a reason that can pass.
            StorageRejectedError: The storage rejected the data.
        """
