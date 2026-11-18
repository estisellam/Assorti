"""outfit_adele_metadata

Revision ID: 0006
Revises: 0005
Create Date: 2026-07-28 23:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006"
down_revision: Union[str, Sequence[str], None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add optional Adèle-generated outfit metadata columns."""
    with op.batch_alter_table("outfits", schema=None) as batch_op:
        batch_op.add_column(sa.Column("generated_by", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("source_conversation_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("style_label", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("color_strategy", sa.String(length=100), nullable=True))


def downgrade() -> None:
    """Remove Adèle-generated outfit metadata columns."""
    with op.batch_alter_table("outfits", schema=None) as batch_op:
        batch_op.drop_column("color_strategy")
        batch_op.drop_column("style_label")
        batch_op.drop_column("source_conversation_id")
        batch_op.drop_column("generated_by")
