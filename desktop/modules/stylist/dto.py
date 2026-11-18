"""View-state DTOs for the Adèle stylist module."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

MessageStatus = Literal[
    "sent",
    "thinking",
    "streaming",
    "partial",
    "complete",
    "error",
]

MESSAGE_STATUS_SENT: MessageStatus = "sent"
MESSAGE_STATUS_THINKING: MessageStatus = "thinking"
MESSAGE_STATUS_STREAMING: MessageStatus = "streaming"
MESSAGE_STATUS_PARTIAL: MessageStatus = "partial"
MESSAGE_STATUS_COMPLETE: MessageStatus = "complete"
MESSAGE_STATUS_ERROR: MessageStatus = "error"


@dataclass(frozen=True)
class QuickActionSpec:
    """Premium quick action card definition."""

    action_id: str
    icon_name: str
    title: str
    subtitle: str
    explicit_intent: str
    message: str
    requested_occasion: str | None = None
    requested_season: str | None = None
    requested_style: str | None = None


@dataclass
class ConversationSummaryState:
    """Conversation list entry for the sidebar."""

    id: str
    title: str
    message_count: int
    updated_at: str


@dataclass
class MessageState:
    """Renderable conversation message."""

    id: str
    role: str
    content: str
    created_at: str
    structured_payload: dict[str, Any] | None = None
    status: MessageStatus = MESSAGE_STATUS_SENT
    error_message: str | None = None


@dataclass
class StylistViewState:
    """Aggregate view state for the stylist screen."""

    conversations: list[ConversationSummaryState] = field(default_factory=list)
    active_conversation_id: str | None = None
    messages: list[MessageState] = field(default_factory=list)
    is_loading_conversations: bool = False
    is_loading_messages: bool = False
    is_sending: bool = False
    error_message: str | None = None
    clothing_items_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    outfits_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    clarification_field: str | None = None
    clarification_choices: list[tuple[str, str | int]] = field(default_factory=list)
    active_intent: str | None = None
    user_avatar_bytes: bytes | None = None
    user_initial: str = "Y"
    saved_outfit_signatures: set[tuple[str, ...]] = field(default_factory=set)
    saving_outfit_signature: tuple[str, ...] | None = None
    toast_message: str | None = None
