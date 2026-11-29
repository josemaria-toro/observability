"""The table of the batches of logs, one for each message that was stored."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column

from observability.adapters.outbound.persistence.models.database_model import DatabaseModel


class LogBatchModel(DatabaseModel):
    """A batch of logs. Its identifier is the `messageId` of the message that carried it."""

    __tablename__ = "log_batches"
    __table_args__ = (
        CheckConstraint("total_logs >= 1", name="total_logs_positive"),
        Index("ix_log_batches_created_at", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    total_logs: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
