"""Durable ownership and reconciliation metadata, never file content."""
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.database import Base


class StoredFile(Base):
    __tablename__ = 'stored_files'
    __table_args__ = (
        CheckConstraint("state IN ('pending','available','delete_pending','deleted')", name='ck_stored_files_state'),
        CheckConstraint("purpose IN ('garment','avatar')", name='ck_stored_files_purpose'),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    # No users FK: inventory must survive deletion and interrupted cleanup.
    owner_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey('account_lifecycle.user_id'), nullable=False, index=True)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    purpose: Mapped[str] = mapped_column(String(16), nullable=False)
    provenance: Mapped[str] = mapped_column(String(32), nullable=False, default='authenticated_upload')
    state: Mapped[str] = mapped_column(String(16), nullable=False, default='pending', index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    available_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deletion_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error_code: Mapped[str | None] = mapped_column(String(32))
