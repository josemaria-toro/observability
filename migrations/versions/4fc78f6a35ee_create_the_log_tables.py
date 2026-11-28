"""create the log tables

Revision ID: 4fc78f6a35ee
Revises:
Create Date: 2026-11-28 12:00:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "4fc78f6a35ee"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the batches and the logs, with the keys and the indexes of the first version."""
    op.create_table(
        "log_batches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("total_logs", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("total_logs >= 1", name=op.f("ck_log_batches_total_logs_positive")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_log_batches")),
    )
    op.create_table(
        "logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column("application", sa.Text(), nullable=False),
        sa.Column("environment", sa.Text(), nullable=False),
        sa.Column("version", sa.Text(), nullable=False),
        sa.Column("host", sa.Text(), nullable=False),
        sa.Column("origin_ip", postgresql.INET(), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("level", sa.Text(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("trace_id", sa.Text(), nullable=True),
        sa.Column("span_id", sa.Text(), nullable=True),
        sa.Column("parent_span_id", sa.Text(), nullable=True),
        sa.Column("attributes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(
            ["batch_id"], ["log_batches.id"], name=op.f("fk_logs_batch_id_log_batches")
        ),
        sa.PrimaryKeyConstraint("id", "created_at", name=op.f("pk_logs")),
    )
    op.create_index(
        "ix_logs_application_environment_timestamp",
        "logs",
        ["application", "environment", "timestamp"],
    )
    op.create_index(
        "ix_logs_trace_id_timestamp",
        "logs",
        ["trace_id", "timestamp"],
        postgresql_where=sa.text("trace_id IS NOT NULL"),
    )


def downgrade() -> None:
    """Remove the logs and the batches."""
    op.drop_index("ix_logs_trace_id_timestamp", table_name="logs")
    op.drop_index("ix_logs_application_environment_timestamp", table_name="logs")
    op.drop_table("logs")
    op.drop_table("log_batches")
