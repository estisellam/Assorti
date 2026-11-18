"""clothing_recommendation_events

Revision ID: 0011
Revises: 0010
Create Date: 2026-09-23

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.database.dialects import empty_json_server_default


revision: str = "0011"
down_revision: Union[str, Sequence[str], None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    dialect_name = op.get_bind().dialect.name
    op.create_table(
        "recommendation_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=True),
        sa.Column(
            "item_ids",
            sa.JSON(),
            nullable=False,
            server_default=empty_json_server_default(dialect_name=dialect_name),
        ),
        sa.Column(
            "context",
            sa.JSON(),
            nullable=False,
            server_default=empty_json_server_default(dialect_name=dialect_name),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_recommendation_events_user_id", "recommendation_events", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_recommendation_events_user_id", table_name="recommendation_events")
    op.drop_table("recommendation_events")
