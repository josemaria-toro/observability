"""Publisher of the valid logs to RabbitMQ."""

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import uuid4

from aio_pika import DeliveryMode, Message
from aio_pika.abc import AbstractExchange
from aio_pika.exceptions import AMQPError, ChannelInvalidStateError

from observability.adapters.common.messaging.entity_topology import EntityTopology
from observability.adapters.common.messaging.logs_received_message import LogsReceivedMessage
from observability.application.errors.logs_not_published_error import LogsNotPublishedError
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject


class RabbitMqLogsPublisher:
    """Publishes the logs of a batch in one persistent message, and waits for its confirmation."""

    def __init__(
        self, exchange: AbstractExchange, topology: EntityTopology, timeout_seconds: float
    ) -> None:
        """Create the publisher.

        Args:
            exchange: The declared exchange, on a channel with confirms and returns that raise.
            topology: The entity whose messages it publishes, for their routing key and type.
            timeout_seconds: How long to wait for the confirmation of the broker.
        """
        self._exchange = exchange
        self._topology = topology
        self._timeout_seconds = timeout_seconds

    async def publish(
        self,
        context: ApplicationContextValueObject,
        origin_ip: str | None,
        logs: Sequence[LogEntryValueObject],
    ) -> None:
        """Publish the logs of a batch.

        The message is mandatory, so one that cannot be routed to a queue counts as not published.

        Args:
            context: The application that sent the batch.
            origin_ip: The address the request came from, when it is known.
            logs: The valid logs of the batch.

        Raises:
            LogsNotPublishedError: The broker did not confirm the publication, or refused it.
        """
        body = LogsReceivedMessage.from_batch(context, origin_ip, logs).model_dump_json(
            by_alias=True
        )
        message_id = str(uuid4())
        timestamp = datetime.now(UTC)
        message = Message(
            body=body.encode("utf-8"),
            content_type="application/json",
            content_encoding="utf-8",
            delivery_mode=DeliveryMode.PERSISTENT,
            message_id=message_id,
            correlation_id=message_id,
            timestamp=timestamp,
            type=self._topology.message_type,
            headers={
                "messageId": message_id,
                "correlationId": message_id,
                "timestamp": timestamp.isoformat(),
                "type": self._topology.message_type,
                "schemaVersion": 1,
            },
        )
        try:
            await self._exchange.publish(
                message,
                routing_key=self._topology.routing_key,
                mandatory=True,
                timeout=self._timeout_seconds,
            )
        except (AMQPError, ChannelInvalidStateError, TimeoutError, OSError) as error:
            raise LogsNotPublishedError(type(error).__name__) from error
