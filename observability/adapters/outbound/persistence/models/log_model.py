"""The table of the logs."""

from datetime import datetime
from ipaddress import IPv4Address, IPv6Address
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from observability.adapters.outbound.persistence.models.database_model import DatabaseModel


class LogModel(DatabaseModel):
    """A stored log, with the data of the application that sent it.

    The key includes `created_at` so that the table can be partitioned by time later: PostgreSQL
    requires the partition column in the primary key. `timestamp` is the moment that the client
    says, and `created_at` is the moment that the platform stored the log.
    """

    __tablename__ = "logs"
    __table_args__ = (
        Index("ix_logs_created_at", "created_at"),
        Index(
            "ix_logs_application_environment_timestamp", "application", "environment", "timestamp"
        ),
        Index(
            "ix_logs_trace_id_timestamp",
            "trace_id",
            "timestamp",
            postgresql_where=text("trace_id IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    batch_id: Mapped[UUID] = mapped_column(ForeignKey("log_batches.id"))
    application: Mapped[str] = mapped_column(Text)
    environment: Mapped[str] = mapped_column(Text)
    version: Mapped[str] = mapped_column(Text)
    host: Mapped[str] = mapped_column(Text)
    origin_ip: Mapped[IPv4Address | IPv6Address | None] = mapped_column(INET)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    level: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)
    trace_id: Mapped[str | None] = mapped_column(Text)
    span_id: Mapped[str | None] = mapped_column(Text)
    parent_span_id: Mapped[str | None] = mapped_column(Text)
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONB)
