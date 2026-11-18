"""clothing_item_fashion_metadata

Revision ID: 0005
Revises: 0004
Create Date: 2026-07-28 21:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: Union[str, Sequence[str], None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add fashion metadata columns to clothing_items."""
    with op.batch_alter_table("clothing_items", schema=None) as batch_op:
        batch_op.add_column(sa.Column("fashion_metadata", sa.JSON(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "analysis_status",
                sa.String(length=32),
                nullable=False,
                server_default="pending",
            )
        )


def downgrade() -> None:
    """Remove fashion metadata columns from clothing_items."""
    with op.batch_alter_table("clothing_items", schema=None) as batch_op:
        batch_op.drop_column("analysis_status")
        batch_op.drop_column("fashion_metadata")
