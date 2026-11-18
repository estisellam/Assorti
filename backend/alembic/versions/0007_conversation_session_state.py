"""conversation_session_state

Revision ID: 0007
Revises: 0006
Create Date: 2026-07-28 23:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0007"
down_revision: Union[str, Sequence[str], None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add JSON session state for conversation-scoped temporary garments."""
    with op.batch_alter_table("ai_conversations", schema=None) as batch_op:
        batch_op.add_column(sa.Column("session_state", sa.JSON(), nullable=True))


def downgrade() -> None:
    """Remove conversation session state."""
    with op.batch_alter_table("ai_conversations", schema=None) as batch_op:
        batch_op.drop_column("session_state")
