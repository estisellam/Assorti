"""skirts_and_bags_categories

Give skirts and bags their own system wardrobe categories instead of being
folded into "Bottoms" and "Accessories" respectively (Phase 3.5x garment
classification quality pass).

Revision ID: 0014
Revises: 0013
Create Date: 2026-11-22 00:00:00.000000

"""
from typing import Sequence, Union
from uuid import UUID

from alembic import op
import sqlalchemy as sa


revision: str = "0014"
down_revision: Union[str, Sequence[str], None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SKIRTS_ID = UUID("11111111-1111-4111-8111-111111111108")
BAGS_ID = UUID("11111111-1111-4111-8111-111111111109")


def upgrade() -> None:
    categories_table = sa.table(
        "categories",
        sa.column("id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("slug", sa.String()),
        sa.column("icon", sa.String()),
        sa.column("sort_order", sa.Integer()),
        sa.column("is_system", sa.Boolean()),
    )
    op.bulk_insert(
        categories_table,
        [
            {
                "id": SKIRTS_ID,
                "name": "Skirts",
                "slug": "skirts",
                "icon": "skirt",
                "sort_order": 8,
                "is_system": True,
            },
            {
                "id": BAGS_ID,
                "name": "Bags",
                "slug": "bags",
                "icon": "bag",
                "sort_order": 9,
                "is_system": True,
            },
        ],
    )


def downgrade() -> None:
    categories_table = sa.table(
        "categories",
        sa.column("id", sa.Uuid()),
    )
    op.execute(
        categories_table.delete().where(categories_table.c.id.in_([SKIRTS_ID, BAGS_ID]))
    )
