"""Command to ingest a batch of logs."""

from collections.abc import Sequence
from dataclasses import dataclass

from observability.application.commands.ingest_logs.ingest_log_entry_command import (
    IngestLogEntryCommand,
)
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)


@dataclass(frozen=True, slots=True)
class IngestLogsCommand:
    """A batch of logs, with the application that sends it and the origin IP of the request."""

    context: ApplicationContextValueObject
    origin_ip: str | None
    logs: Sequence[IngestLogEntryCommand]
