"""calendar day outfit assignments

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-04 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0018"
down_revision: Union[str, Sequence[str], None] = "0017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create calendar_entries, one saved outfit per user per day."""
    op.create_table(
        "calendar_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("outfit_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        # user_id uses NO ACTION to avoid SQL Server error 1785 (multiple cascade
        # paths through users → outfits). Outfit removal still clears the day.
        sa.ForeignKeyConstraint(["outfit_id"], ["outfits.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="NO ACTION"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "entry_date", name="uq_calendar_entries_user_date"),
    )
    op.create_index(
        "ix_calendar_entries_user_date",
        "calendar_entries",
        ["user_id", "entry_date"],
        unique=False,
    )


def downgrade() -> None:
    """Drop calendar_entries."""
    op.drop_index("ix_calendar_entries_user_date", table_name="calendar_entries")
    op.drop_table("calendar_entries")
