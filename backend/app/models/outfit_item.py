"""Outfit item junction ORM model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.database import Base

if TYPE_CHECKING:
    from app.models.clothing_item import ClothingItem
    from app.models.outfit import Outfit


class OutfitItem(Base):
    """Association between an outfit and a clothing item."""

    __tablename__ = "outfit_items"
    __table_args__ = (
        UniqueConstraint("outfit_id", "clothing_item_id", name="uq_outfit_items_outfit_clothing"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    outfit_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("outfits.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    clothing_item_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("clothing_items.id", ondelete="NO ACTION"),
        index=True,
        nullable=False,
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    outfit: Mapped[Outfit] = relationship(back_populates="outfit_items")
    clothing_item: Mapped[ClothingItem] = relationship(back_populates="outfit_items")
