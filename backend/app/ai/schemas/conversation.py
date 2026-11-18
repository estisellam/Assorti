"""Conversation request and response schemas for Adèle."""

from datetime import datetime
from math import ceil
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.ai.schemas.message import MessageResponse

DEFAULT_CONVERSATION_TITLE = "New conversation"


class ConversationCreate(BaseModel):
    """Payload for starting a new conversation thread."""

    title: str | None = Field(default=None, max_length=255)


class ConversationUpdate(BaseModel):
    """Payload for updating a conversation thread."""

    title: str = Field(min_length=1, max_length=255)


class ConversationSummaryResponse(BaseModel):
    """Summary representation of a conversation thread."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(BaseModel):
    """Detailed conversation representation including message history."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    messages: list[MessageResponse]
    created_at: datetime
    updated_at: datetime


class ConversationListResponse(BaseModel):
    """Paginated list wrapper for conversation threads."""

    items: list[ConversationSummaryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

    @classmethod
    def build(
        cls,
        *,
        items: list[ConversationSummaryResponse],
        total: int,
        page: int,
        page_size: int,
    ) -> "ConversationListResponse":
        """Create a paginated response with computed page metadata."""
        total_pages = ceil(total / page_size) if total > 0 else 0
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
