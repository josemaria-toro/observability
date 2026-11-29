"""The names of the queues and of the routing keys of an entity, derived from its name."""

import re
from dataclasses import dataclass

_NAME = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")


@dataclass(frozen=True, slots=True)
class EntityTopology:
    """Where the messages of one entity travel in the exchange `ingestion`.

    Every entity has its own queue, its own retry queues and its own dead-letter queue. They are all
    derived from its name, in kebab-case, such as `logs` or `http-requests`, so that a new entity
    is one value and no name is written by hand.
    """

    name: str

    def __post_init__(self) -> None:
        """Check that the name is in kebab-case.

        Raises:
            ValueError: The name is not in kebab-case.
        """
        if not _NAME.fullmatch(self.name):
            raise ValueError(f"The name of an entity must be in kebab-case, not {self.name!r}")

    @property
    def dead_letter_queue_name(self) -> str:
        """The queue where the messages that cannot be stored wait for a person."""
        return f"{self.queue_name}-dlq"

    @property
    def dead_letter_routing_key(self) -> str:
        """The routing key that leads to the dead-letter queue."""
        return f"{self.name}.dead"

    @property
    def message_type(self) -> str:
        """The type of the messages of the entity, which is also their routing key."""
        return self.routing_key

    @property
    def queue_name(self) -> str:
        """The queue that the worker consumes."""
        return f"persist-{self.name}"

    @property
    def routing_key(self) -> str:
        """The routing key of the messages that the ingestion publishes."""
        return f"{self.name}.received"

    def retry_queue_name(self, delay_seconds: int) -> str:
        """Return the name of the retry queue of a delay, such as `persist-logs-retry-10s`.

        Args:
            delay_seconds: The delay of the retry.

        Returns:
            The name of the queue.
        """
        return f"{self.queue_name}-retry-{delay_seconds}s"

    def retry_routing_key(self, delay_seconds: int) -> str:
        """Return the routing key that leads to the retry queue of a delay.

        Args:
            delay_seconds: The delay of the retry.

        Returns:
            The routing key.
        """
        return f"{self.name}.retry.{delay_seconds}s"
