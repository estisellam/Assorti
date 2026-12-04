"""Saved outfit assigned to a calendar day."""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from app.database.database import Base
from sqlalchemy import Date, DateTime, ForeignKey, Index, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from app.models.outfit import Outfit
    from app.models.user import User


class CalendarEntry(Base):
    """One saved outfit planned for a single day."""

    __tablename__ = "calendar_entries"
    __table_args__ = (
        UniqueConstraint("user_id", "entry_date", name="uq_calendar_entries_user_date"),
        Index("ix_calendar_entries_user_date", "user_id", "entry_date"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="NO ACTION"),
        nullable=False,
    )
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    outfit_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("outfits.id", ondelete="CASCADE"),
        nullable=False,
    )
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

    user: Mapped[User] = relationship(back_populates="calendar_entries")
    outfit: Mapped[Outfit] = relationship()
