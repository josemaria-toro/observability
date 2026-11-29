"""Hands a failed message over to a retry queue or to the dead-letter queue."""

from collections.abc import Sequence

from aio_pika import DeliveryMode, Message
from aio_pika.abc import AbstractExchange, AbstractIncomingMessage
from aio_pika.exceptions import AMQPError, ChannelInvalidStateError

from observability.adapters.common.messaging.entity_topology import EntityTopology
from observability.adapters.inbound.workers.failure_reason import FailureReason
from observability.adapters.inbound.workers.message_not_handed_over_error import (
    MessageNotHandedOverError,
)

ATTEMPT_HEADER = "attempt"
FAILURE_REASON_HEADER = "failureReason"


class FailedMessageHandler:
    """Republishes a failed message with the exchange `ingestion`, and waits for the confirmation.

    The original message is not touched here: the caller acknowledges it only when this handler
    returns, so a message is never lost between the two queues.
    """

    def __init__(
        self,
        exchange: AbstractExchange,
        topology: EntityTopology,
        delays_seconds: Sequence[int],
        timeout_seconds: float,
    ) -> None:
        """Create the handler.

        Args:
            exchange: The exchange `ingestion`, on a channel with confirms and returns that raise.
            topology: The entity whose messages the handler republishes, for its keys.
            delays_seconds: The delay of each retry; there are as many attempts as delays.
            timeout_seconds: How long to wait for the confirmation of the broker.
        """
        self._exchange = exchange
        self._topology = topology
        self._delays_seconds = list(delays_seconds)
        self._timeout_seconds = timeout_seconds

    async def dead_letter(self, message: AbstractIncomingMessage, reason: FailureReason) -> None:
        """Send a message to the dead-letter queue.

        Args:
            message: The message that failed.
            reason: Why it goes to the dead-letter queue.

        Raises:
            MessageNotHandedOverError: The broker did not confirm the republication.
        """
        await self._republish(
            message, self._topology.dead_letter_routing_key, self._attempt(message), reason
        )

    async def retry(self, message: AbstractIncomingMessage, reason: FailureReason) -> None:
        """Send a message to the retry queue of its attempt, or to the dead-letter queue.

        Args:
            message: The message that failed for a reason that can pass.
            reason: Why it failed.

        Raises:
            MessageNotHandedOverError: The broker did not confirm the republication.
        """
        attempt = self._attempt(message)
        if attempt >= len(self._delays_seconds):
            await self.dead_letter(message, FailureReason.RETRIES_EXHAUSTED)
            return
        routing_key = self._topology.retry_routing_key(self._delays_seconds[attempt])
        await self._republish(message, routing_key, attempt + 1, reason)

    @staticmethod
    def _attempt(message: AbstractIncomingMessage) -> int:
        value = message.headers.get(ATTEMPT_HEADER, 0)
        return value if isinstance(value, int) and value >= 0 else 0

    async def _republish(
        self,
        message: AbstractIncomingMessage,
        routing_key: str,
        attempt: int,
        reason: FailureReason,
    ) -> None:
        # The headers that the broker adds, such as x-death, are not copied: they describe the
        # previous trip of the message and would grow with every retry.
        headers = {key: value for key, value in message.headers.items() if not key.startswith("x-")}
        headers[ATTEMPT_HEADER] = attempt
        headers[FAILURE_REASON_HEADER] = reason.value
        republished = Message(
            body=message.body,
            headers=headers,
            content_type=message.content_type,
            content_encoding=message.content_encoding,
            delivery_mode=DeliveryMode.PERSISTENT,
            message_id=message.message_id,
            correlation_id=message.correlation_id,
            timestamp=message.timestamp,
            type=message.type,
        )
        try:
            await self._exchange.publish(
                republished, routing_key=routing_key, mandatory=True, timeout=self._timeout_seconds
            )
        except (AMQPError, ChannelInvalidStateError, TimeoutError, OSError) as error:
            raise MessageNotHandedOverError(type(error).__name__) from error
