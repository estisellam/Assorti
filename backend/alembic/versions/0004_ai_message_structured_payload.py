"""ai_message_structured_payload

Revision ID: 0004
Revises: 0003
Create Date: 2026-07-28 15:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004"
down_revision: Union[str, Sequence[str], None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add structured_payload column to ai_messages."""
    with op.batch_alter_table("ai_messages", schema=None) as batch_op:
        batch_op.add_column(sa.Column("structured_payload", sa.JSON(), nullable=True))


def downgrade() -> None:
    """Remove structured_payload column from ai_messages."""
    with op.batch_alter_table("ai_messages", schema=None) as batch_op:
        batch_op.drop_column("structured_payload")
