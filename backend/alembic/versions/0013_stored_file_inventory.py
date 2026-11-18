"""New-file ownership inventory only; no filesystem scan or historical backfill.

Revision ID: 0013
Revises: 0012
"""
from alembic import op
import sqlalchemy as sa

revision = '0013'
down_revision = '0012'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'stored_files',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('owner_id', sa.Uuid(), sa.ForeignKey('account_lifecycle.user_id'), nullable=False),
        sa.Column('storage_key', sa.String(512), nullable=False, unique=True),
        sa.Column('purpose', sa.String(16), nullable=False),
        sa.Column('provenance', sa.String(32), nullable=False),
        sa.Column('state', sa.String(16), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('available_at', sa.DateTime(timezone=True)),
        sa.Column('deletion_requested_at', sa.DateTime(timezone=True)),
        sa.Column('deleted_at', sa.DateTime(timezone=True)),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('last_error_code', sa.String(32)),
        sa.CheckConstraint("state IN ('pending','available','delete_pending','deleted')", name='ck_stored_files_state'),
        sa.CheckConstraint("purpose IN ('garment','avatar')", name='ck_stored_files_purpose'),
    )
    op.create_index('ix_stored_files_owner_id', 'stored_files', ['owner_id'])
    op.create_index('ix_stored_files_state', 'stored_files', ['state'])


def downgrade():
    raise RuntimeError('Unsafe downgrade: preserve file ownership and pending cleanup records')
