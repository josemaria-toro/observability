"""Consumer of the queue `persist-logs`."""

import asyncio
import logging

from aio_pika.abc import AbstractIncomingMessage, AbstractQueue

from observability.adapters.inbound.workers.failed_message_handler import FailedMessageHandler
from observability.adapters.inbound.workers.failure_reason import FailureReason
from observability.adapters.inbound.workers.message_not_handed_over_error import (
    MessageNotHandedOverError,
)
from observability.adapters.inbound.workers.received_message_reader import ReceivedMessageReader
from observability.adapters.inbound.workers.unreadable_message_error import UnreadableMessageError
from observability.application.commands.persist_logs.persist_logs_use_case import (
    PersistLogsUseCase,
)
from observability.application.errors.storage_rejected_error import StorageRejectedError
from observability.application.errors.storage_unavailable_error import StorageUnavailableError

_logger = logging.getLogger(__name__)


class PersistLogsConsumer:
    """Stores each message, and acknowledges it only when it is stored or handed over.

    A message is stored, retried or kept in the dead-letter queue, and it is acknowledged only
    after one of the three. If the process stops before that, the message is not acknowledged and
    the broker delivers it again. The logs record the `messageId` and the reason, and never the
    origin IP or the content of a log.
    """

    def __init__(
        self,
        queue: AbstractQueue,
        reader: ReceivedMessageReader,
        use_case: PersistLogsUseCase,
        failures: FailedMessageHandler,
        handover_pause_seconds: float = 1.0,
    ) -> None:
        """Create the consumer.

        Args:
            queue: The queue `persist-logs`, on a channel with the prefetch already set.
            reader: Turns a message into the command.
            use_case: Stores the batch.
            failures: Republishes the messages that failed.
            handover_pause_seconds: Pause before a message that could not be handed over goes
                back to the queue, so that it does not return at once while the broker refuses it.
        """
        self._queue = queue
        self._reader = reader
        self._use_case = use_case
        self._failures = failures
        self._handover_pause_seconds = handover_pause_seconds
        self._consumer_tag: str | None = None
        self._in_progress = 0
        self._idle = asyncio.Event()
        self._idle.set()

    async def handle(self, message: AbstractIncomingMessage) -> None:
        """Process one message. It is the callback of the consumer."""
        self._in_progress += 1
        self._idle.clear()
        try:
            await self._process(message)
        finally:
            self._in_progress -= 1
            if self._in_progress == 0:
                self._idle.set()

    async def start(self) -> None:
        """Start taking messages from the queue."""
        self._consumer_tag = await self._queue.consume(self.handle)

    async def stop(self) -> None:
        """Take no more messages, and wait for the ones that are being processed."""
        if self._consumer_tag is not None:
            await self._queue.cancel(self._consumer_tag)
            self._consumer_tag = None
        await self._idle.wait()

    async def _hand_over(
        self, message: AbstractIncomingMessage, retry: bool, reason: FailureReason
    ) -> None:
        """Republish a failed message and acknowledge the original, or leave it in the queue."""
        message_id = message.headers.get("messageId")
        try:
            if retry:
                await self._failures.retry(message, reason)
            else:
                await self._failures.dead_letter(message, reason)
        except MessageNotHandedOverError as error:
            _logger.warning("Message %s stays in the queue: %s", message_id, error)
            await asyncio.sleep(self._handover_pause_seconds)
            await message.nack(requeue=True)
            return
        _logger.warning("Message %s handed over after a failure: %s", message_id, reason.value)
        await message.ack()

    async def _process(self, message: AbstractIncomingMessage) -> None:
        try:
            command = self._reader.read(message.body, message.headers)
        except UnreadableMessageError as error:
            _logger.warning("Message %s: %s", message.headers.get("messageId"), error)
            await self._hand_over(message, retry=False, reason=FailureReason.UNREADABLE)
            return
        try:
            await self._use_case.handle(command)
        except StorageRejectedError:
            await self._hand_over(message, retry=False, reason=FailureReason.STORAGE_REJECTED)
        except StorageUnavailableError:
            await self._hand_over(message, retry=True, reason=FailureReason.STORAGE_UNAVAILABLE)
        except Exception:
            # An unexpected error may pass, so the message is retried and, if it does not pass,
            # it ends in the dead-letter queue: it is never lost and never loops forever.
            _logger.exception("Unexpected error storing the message %s", command.batch_id)
            await self._hand_over(message, retry=True, reason=FailureReason.UNEXPECTED)
        else:
            await message.ack()
