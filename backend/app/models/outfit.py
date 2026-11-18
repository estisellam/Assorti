"""Outfit ORM model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.database import Base

if TYPE_CHECKING:
    from app.models.outfit_item import OutfitItem
    from app.models.user import User


class Outfit(Base):
    """Curated combination of clothing items forming a complete look."""

    __tablename__ = "outfits"
    __table_args__ = (
        Index("ix_outfits_user_id_name", "user_id", "name"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    season: Mapped[str | None] = mapped_column(String(50), nullable=True)
    occasion: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    image_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    generated_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source_conversation_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    style_label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    color_strategy: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped[User] = relationship(back_populates="outfits")
    outfit_items: Mapped[list[OutfitItem]] = relationship(
        back_populates="outfit",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="OutfitItem.sort_order",
    )
