"""Port to hand the valid logs over to the messaging broker."""

from collections.abc import Sequence
from typing import Protocol

from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject


class LogsPublisher(Protocol):
    """Publishes the valid logs of a batch in one message, and waits for its confirmation."""

    async def publish(
        self,
        context: ApplicationContextValueObject,
        origin_ip: str | None,
        logs: Sequence[LogEntryValueObject],
    ) -> None:
        """Publish the logs of a batch.

        Args:
            context: The application that sent the batch.
            origin_ip: The address the request came from, when it is known.
            logs: The valid logs of the batch.

        Raises:
            LogsNotPublishedError: The broker did not confirm the publication.
        """
