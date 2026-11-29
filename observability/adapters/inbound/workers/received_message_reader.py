"""Reads a message of the queue and turns it into the command that stores it."""

import ipaddress
import json
from collections.abc import Mapping
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from observability.adapters.common.messaging.logs_received_message import LogsReceivedMessage
from observability.adapters.inbound.workers.unreadable_message_error import UnreadableMessageError
from observability.application.commands.persist_logs.persist_logs_command import PersistLogsCommand
from observability.domain.errors.invalid_log_error import InvalidLogError
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject

SUPPORTED_SCHEMA_VERSION = 1


class ReceivedMessageReader:
    """Checks a message as strictly as the ingestion does, because the queue is a boundary."""

    def read(self, body: bytes, headers: Mapping[str, Any]) -> PersistLogsCommand:
        """Read a message.

        Args:
            body: The body of the message.
            headers: The headers of the message.

        Returns:
            The command that stores the batch of the message.

        Raises:
            UnreadableMessageError: The message is not valid JSON, has no `messageId` that is a
                UUID, has an unsupported `schemaVersion`, has no logs, or carries an invalid log.
        """
        batch_id = self._batch_id(headers)
        message = self._message(body)
        try:
            logs = [
                LogEntryValueObject.create(
                    timestamp=log.timestamp,
                    level=log.level,
                    message=log.message,
                    trace_id=log.trace_id,
                    span_id=log.span_id,
                    parent_span_id=log.parent_span_id,
                    attributes=log.attributes,
                )
                for log in message.logs
            ]
        except InvalidLogError as error:
            raise UnreadableMessageError(f"a log is invalid ({error.reason.value})") from error
        if not logs:
            raise UnreadableMessageError("the message has no logs")
        return PersistLogsCommand(
            batch_id=batch_id,
            context=ApplicationContextValueObject.create(
                application=message.application,
                environment=message.environment,
                version=message.version,
                host=message.host,
            ),
            origin_ip=message.origin_ip,
            logs=logs,
        )

    @staticmethod
    def _batch_id(headers: Mapping[str, Any]) -> UUID:
        try:
            return UUID(str(headers.get("messageId")))
        except ValueError:
            raise UnreadableMessageError(
                "the header messageId is missing or is not a UUID"
            ) from None

    @staticmethod
    def _message(body: bytes) -> LogsReceivedMessage:
        try:
            content = json.loads(body)
        except ValueError:
            raise UnreadableMessageError("the body is not JSON") from None
        if not isinstance(content, dict):
            raise UnreadableMessageError("the body is not a JSON object")
        if content.get("schemaVersion") != SUPPORTED_SCHEMA_VERSION:
            raise UnreadableMessageError("the schemaVersion is not supported")
        try:
            message = LogsReceivedMessage.model_validate(content)
        except ValidationError:
            raise UnreadableMessageError("the body does not match the contract") from None
        if message.origin_ip is not None:
            try:
                ipaddress.ip_address(message.origin_ip)
            except ValueError:
                raise UnreadableMessageError("the origin IP is not an IP address") from None
        return message
