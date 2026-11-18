"""event_store

Revision ID: 0009
Revises: 0008
Create Date: 2026-07-29 15:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0009"
down_revision: Union[str, Sequence[str], None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create append-only events table."""
    op.create_table(
        "events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("aggregate_type", sa.String(length=64), nullable=False),
        sa.Column("aggregate_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_events_aggregate", "events", ["aggregate_type", "aggregate_id"])
    op.create_index("ix_events_user_created", "events", ["user_id", "created_at"])
    op.create_index(op.f("ix_events_event_type"), "events", ["event_type"], unique=False)


def downgrade() -> None:
    """Drop events table."""
    op.drop_index(op.f("ix_events_event_type"), table_name="events")
    op.drop_index("ix_events_user_created", table_name="events")
    op.drop_index("ix_events_aggregate", table_name="events")
    op.drop_table("events")
