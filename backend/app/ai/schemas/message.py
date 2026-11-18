"""Message request and response schemas for Adèle conversations."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.item_evaluation import ItemEvaluationMetadata
from app.ai.language_policy import PRODUCT_LANGUAGE
from app.ai.schemas.structured_response import AdelleStructuredResponse


class MessageCreateRequest(BaseModel):
    """Payload for sending a message to Adèle within a conversation."""

    content: str = Field(min_length=1, max_length=4000)
    locale: str | None = Field(default="en", max_length=16)
    explicit_intent: AdelleIntent | str | None = None
    requested_style: str | None = Field(default=None, max_length=100)
    requested_occasion: str | None = Field(default=None, max_length=100)
    requested_season: str | None = Field(default=None, max_length=100)
    creativity_level: int | None = Field(default=None, ge=1, le=5)
    item_evaluation_metadata: ItemEvaluationMetadata | None = None
    must_include_item_ids: list[UUID] = Field(default_factory=list)
    request_id: str | None = Field(default=None, max_length=64)
    developer_mode: bool = False

    @model_validator(mode="after")
    def product_language(self):
        # Product policy for new turns only. Preserve historical messages and
        # multilingual helpers so future localization remains possible.
        self.locale = PRODUCT_LANGUAGE
        return self


class MessageResponse(BaseModel):
    """Public representation of a conversation message."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: str
    content: str
    structured_payload: AdelleStructuredResponse | None = None
    created_at: datetime


class SendMessageResponse(BaseModel):
    """Structured response returned after Adèle processes a user message."""

    conversation_id: UUID
    intent: AdelleIntent
    intent_source: str
    user_message: MessageResponse
    assistant_message: MessageResponse
    structured_response: AdelleStructuredResponse
    debug_trace: dict[str, object] | None = None
