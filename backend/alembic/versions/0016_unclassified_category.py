"""unclassified_category

Items waiting on classification were stored under Tops, because that category
is first in sort order. Give them their own system category instead.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-02 00:00:00.000000

"""
from typing import Sequence, Union
from uuid import UUID

from alembic import op
import sqlalchemy as sa


revision: str = "0016"
down_revision: Union[str, Sequence[str], None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UNCLASSIFIED_ID = UUID("11111111-1111-4111-8111-111111111110")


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
                "id": UNCLASSIFIED_ID,
                "name": "Unclassified",
                "slug": "unclassified",
                "icon": "tag",
                "sort_order": 10,
                "is_system": True,
            },
        ],
    )


def downgrade() -> None:
    categories_table = sa.table(
        "categories",
        sa.column("id", sa.Uuid()),
    )
    op.execute(categories_table.delete().where(categories_table.c.id == UNCLASSIFIED_ID))
