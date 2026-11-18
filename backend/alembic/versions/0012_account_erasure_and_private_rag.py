"""Durable account erasure and relational private RAG; no legacy JSON import.

Revision ID: 0012
Revises: 0011
"""
from alembic import op
import sqlalchemy as sa

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade():
    lifecycle = op.create_table(
        "account_lifecycle",
        sa.Column("user_id", sa.Uuid(), primary_key=True),
        sa.Column("generation", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
    )
    users = sa.table("users", sa.column("id", sa.Uuid()))
    op.execute(lifecycle.insert().from_select(
        ["user_id", "generation", "state"],
        sa.select(users.c.id, sa.literal(0), sa.literal("active")),
    ))
    op.create_table(
        "private_rag_documents",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("account_lifecycle.user_id"), primary_key=True),
        sa.Column("document_id", sa.String(255), primary_key=True),
        sa.Column("payload", sa.JSON(), nullable=False),
    )


def downgrade():
    # Dropping fences would permit resurrection by old snapshots/code.
    raise RuntimeError("Unsafe downgrade: preserve erasure fences; forward recovery required")
