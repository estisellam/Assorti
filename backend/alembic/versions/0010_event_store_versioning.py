"""event_store_versioning

Revision ID: 0010
Revises: 0009
Create Date: 2026-07-29 20:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.database.dialects import empty_json_server_default


revision: str = "0010"
down_revision: Union[str, Sequence[str], None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add version and metadata columns; backfill sequential versions."""
    dialect_name = op.get_bind().dialect.name
    with op.batch_alter_table("events") as batch_op:
        batch_op.add_column(
            sa.Column("version", sa.Integer(), nullable=True),
        )
        batch_op.add_column(
            sa.Column(
                "metadata",
                sa.JSON(),
                nullable=False,
                server_default=empty_json_server_default(dialect_name=dialect_name),
            ),
        )

    connection = op.get_bind()
    # Backfill per-aggregate sequential versions for any pre-existing audit rows.
    rows = connection.execute(
        sa.text(
            "SELECT id, aggregate_type, aggregate_id, created_at "
            "FROM events ORDER BY aggregate_type, aggregate_id, created_at, id"
        )
    ).fetchall()
    counters: dict[tuple[str, str], int] = {}
    for row in rows:
        key = (str(row[1]), str(row[2]))
        counters[key] = counters.get(key, 0) + 1
        connection.execute(
            sa.text("UPDATE events SET version = :version WHERE id = :id"),
            {"version": counters[key], "id": row[0]},
        )

    with op.batch_alter_table("events") as batch_op:
        batch_op.alter_column("version", existing_type=sa.Integer(), nullable=False)
        batch_op.create_unique_constraint(
            "uq_events_aggregate_version",
            ["aggregate_type", "aggregate_id", "version"],
        )
        batch_op.create_index(
            "ix_events_aggregate_version",
            ["aggregate_type", "aggregate_id", "version"],
        )


def downgrade() -> None:
    """Remove versioning columns from the event store."""
    with op.batch_alter_table("events") as batch_op:
        batch_op.drop_index("ix_events_aggregate_version")
        batch_op.drop_constraint("uq_events_aggregate_version", type_="unique")
        batch_op.drop_column("metadata")
        batch_op.drop_column("version")
