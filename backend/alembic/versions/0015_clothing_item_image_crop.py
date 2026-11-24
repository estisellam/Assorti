"""clothing_item_image_crop

Revision 3 ("Quiet luxury") item 9: non-destructive garment photo cropping.
Adds a nullable image_crop JSON column to clothing_items storing the crop
rectangle (x, y, width, height as 0-1 fractions of the original image, plus a
0/90/180/270 rotation) applied on top of the original, unmodified image_path —
the original file is never overwritten, so the crop can always be re-adjusted.

Revision ID: 0015
Revises: 0014
Create Date: 2026-11-24 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0015"
down_revision: Union[str, Sequence[str], None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "clothing_items",
        sa.Column("image_crop", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("clothing_items", "image_crop")
