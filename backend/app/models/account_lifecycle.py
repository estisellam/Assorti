"""Durable erasure control metadata and private derived RAG documents."""
from uuid import UUID

from sqlalchemy import JSON, Integer, String, Uuid, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.database.database import Base


class AccountLifecycle(Base):
    __tablename__ = "account_lifecycle"

    # Deliberately survives deletion of users; never cascade this fence away.
    user_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    generation: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="active")


class PrivateRagDocument(Base):
    __tablename__ = "private_rag_documents"

    user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("account_lifecycle.user_id"), primary_key=True,
    )
    document_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
