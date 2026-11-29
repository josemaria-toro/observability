"""Servicer of the method that ingests a batch of logs."""

from contextlib import suppress
from datetime import UTC, datetime

import grpc
from grpc.aio import ServicerContext

from observability.adapters.inbound.grpc.ingestion_service_binding import IngestionServiceBinding
from observability.adapters.inbound.grpc.origin_ip_resolver import OriginIpResolver
from observability.application.commands.ingest_logs.ingest_log_entry_command import (
    IngestLogEntryCommand,
)
from observability.application.commands.ingest_logs.ingest_logs_command import IngestLogsCommand
from observability.application.commands.ingest_logs.ingest_logs_use_case import IngestLogsUseCase
from observability.application.errors.empty_batch_error import EmptyBatchError
from observability.application.errors.logs_not_published_error import LogsNotPublishedError
from observability.application.errors.too_many_logs_error import TooManyLogsError
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)
from observability.ingestion.v1.log_ingestion_pb2 import (
    IngestLogsRequest,
    IngestLogsResponse,
    LogEntry,
)

SERVICE_NAME = "observability.ingestion.v1.LogIngestionService"


class LogIngestionServicer:
    """Translates gRPC calls into the command, and the errors of the use case into gRPC statuses."""

    def __init__(self, use_case: IngestLogsUseCase, origin_ip_resolver: OriginIpResolver) -> None:
        """Create the servicer.

        Args:
            use_case: The use case that ingests a batch of logs.
            origin_ip_resolver: Resolves the IP address the request came from.
        """
        self._use_case = use_case
        self._origin_ip_resolver = origin_ip_resolver

    def binding(self) -> IngestionServiceBinding:
        """Return the call `IngestLogs` that the server registers.

        Returns:
            The service, the name of the call, its handler and its two messages.
        """
        return IngestionServiceBinding(
            service_name=SERVICE_NAME,
            rpc_name="IngestLogs",
            handler=self.ingest_logs,
            request_class=IngestLogsRequest,
            response_class=IngestLogsResponse,
        )

    async def ingest_logs(
        self,
        request: IngestLogsRequest | None,
        context: ServicerContext[IngestLogsRequest, IngestLogsResponse],
    ) -> IngestLogsResponse:
        """Ingest a batch of logs.

        Args:
            request: The batch, or None when the request could not be read.
            context: The context of the call.

        Returns:
            The counters of logs processed correctly and not.
        """
        if request is None:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "The request cannot be read")
        metadata = {
            key: value
            for key, value in context.invocation_metadata() or ()
            if isinstance(value, str)
        }
        command = IngestLogsCommand(
            # A request without a sender reads as one with every field empty.
            context=ApplicationContextValueObject.create(
                application=request.sender.application,
                environment=request.sender.environment,
                version=request.sender.version,
                host=request.sender.host,
            ),
            origin_ip=self._origin_ip_resolver.resolve(context.peer(), metadata),
            logs=[self._to_command(entry) for entry in request.logs],
        )
        try:
            result = await self._use_case.handle(command)
        except EmptyBatchError as error:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(error))
        except TooManyLogsError as error:
            await context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, str(error))
        except LogsNotPublishedError as error:
            await context.abort(grpc.StatusCode.UNAVAILABLE, str(error))
        return IngestLogsResponse(
            processed_count=result.processed_count, failed_count=result.failed_count
        )

    @staticmethod
    def _to_command(entry: LogEntry) -> IngestLogEntryCommand:
        timestamp: datetime | None = None
        if entry.HasField("timestamp"):
            # A moment out of the range of datetime is treated as a missing one: the log is invalid.
            with suppress(ValueError, OverflowError):
                timestamp = entry.timestamp.ToDatetime(tzinfo=UTC)
        return IngestLogEntryCommand(
            timestamp=timestamp,
            level=entry.level,
            message=entry.message,
            trace_id=entry.trace_id or None,
            span_id=entry.span_id or None,
            parent_span_id=entry.parent_span_id or None,
            attributes=dict(entry.attributes),
            size_bytes=entry.ByteSize(),
        )
