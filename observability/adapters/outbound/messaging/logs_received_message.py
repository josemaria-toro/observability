"""Message published when a batch of valid logs is received."""

from collections.abc import Sequence

from observability.adapters.common.json_model import JsonModel
from observability.adapters.outbound.messaging.log_entry_message import LogEntryMessage
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject


class LogsReceivedMessage(JsonModel):
    """The valid logs of a batch, with the application that sent them and the origin IP."""

    schema_version: int = 1
    application: str
    environment: str
    version: str
    host: str
    origin_ip: str | None
    logs: list[LogEntryMessage]

    @classmethod
    def from_batch(
        cls,
        context: ApplicationContextValueObject,
        origin_ip: str | None,
        logs: Sequence[LogEntryValueObject],
    ) -> LogsReceivedMessage:
        """Build the message of a batch.

        Args:
            context: The application that sent the batch.
            origin_ip: The address the request came from, when it is known.
            logs: The valid logs of the batch.

        Returns:
            The message to publish.
        """
        return cls(
            application=context.application,
            environment=context.environment,
            version=context.version,
            host=context.host,
            originIp=origin_ip,
            logs=[
                LogEntryMessage(
                    timestamp=log.timestamp,
                    level=log.level.value,
                    message=log.message,
                    traceId=log.trace_context.trace_id,
                    spanId=log.trace_context.span_id,
                    parentSpanId=log.trace_context.parent_span_id,
                    attributes=dict(log.attributes),
                )
                for log in logs
            ],
        )
