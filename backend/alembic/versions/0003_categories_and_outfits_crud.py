"""categories_and_outfits_crud

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-26 17:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("categories", schema=None) as batch_op:
        batch_op.add_column(sa.Column("user_id", sa.Uuid(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "is_system",
                sa.Boolean(),
                server_default=sa.true(),
                nullable=False,
            )
        )
        batch_op.create_index(
            batch_op.f("ix_categories_user_id"),
            ["user_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_categories_is_system"),
            ["is_system"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_categories_user_id_users",
            "users",
            ["user_id"],
            ["id"],
            ondelete="CASCADE",
        )

    categories = sa.table(
        "categories",
        sa.column("is_system", sa.Boolean()),
        sa.column("user_id", sa.Uuid()),
    )
    op.execute(
        categories.update()
        .where(categories.c.user_id.is_(None))
        .values(is_system=True)
    )

    with op.batch_alter_table("outfits", schema=None) as batch_op:
        batch_op.add_column(sa.Column("description", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("season", sa.String(length=50), nullable=True))
        batch_op.add_column(
            sa.Column("image_path", sa.String(length=512), nullable=True)
        )

    op.execute("UPDATE outfits SET description = notes")

    with op.batch_alter_table("outfits", schema=None) as batch_op:
        batch_op.drop_column("notes")
        batch_op.create_index(
            "ix_outfits_user_id_name",
            ["user_id", "name"],
            unique=False,
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("outfits", schema=None) as batch_op:
        batch_op.add_column(sa.Column("notes", sa.Text(), nullable=True))

    op.execute("UPDATE outfits SET notes = description")

    with op.batch_alter_table("outfits", schema=None) as batch_op:
        batch_op.drop_index("ix_outfits_user_id_name")
        batch_op.drop_column("image_path")
        batch_op.drop_column("season")
        batch_op.drop_column("description")

    with op.batch_alter_table("categories", schema=None) as batch_op:
        batch_op.drop_constraint("fk_categories_user_id_users", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_categories_is_system"))
        batch_op.drop_index(batch_op.f("ix_categories_user_id"))
        batch_op.drop_column("is_system")
        batch_op.drop_column("user_id")
