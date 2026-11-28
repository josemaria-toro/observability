"""Command to persist a batch of logs."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject


@dataclass(frozen=True, slots=True)
class PersistLogsCommand:
    """A batch that the ingestion published: the identifier of its message and its valid logs."""

    batch_id: UUID
    context: ApplicationContextValueObject
    origin_ip: str | None
    logs: Sequence[LogEntryValueObject]
