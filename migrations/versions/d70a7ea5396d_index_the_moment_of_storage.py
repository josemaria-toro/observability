"""index the moment of storage

Revision ID: d70a7ea5396d
Revises: 4fc78f6a35ee
Create Date: 2026-11-29 08:44:42.704442+00:00

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d70a7ea5396d"
down_revision: str | None = "4fc78f6a35ee"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Index `created_at`, which the deletion of the data that exceeded the retention searches by."""
    op.create_index("ix_logs_created_at", "logs", ["created_at"])
    op.create_index("ix_log_batches_created_at", "log_batches", ["created_at"])


def downgrade() -> None:
    """Remove the indexes."""
    op.drop_index("ix_log_batches_created_at", table_name="log_batches")
    op.drop_index("ix_logs_created_at", table_name="logs")
