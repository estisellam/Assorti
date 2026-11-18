"""AI conversation write-side CQRS commands."""

from dataclasses import dataclass
from uuid import UUID

from app.ai.schemas.conversation import ConversationCreate
from app.ai.schemas.message import MessageCreateRequest
from app.models.user import User


@dataclass(frozen=True, slots=True)
class CreateConversationCommand:
    """Create a new Adèle conversation thread."""

    user: User
    payload: ConversationCreate


@dataclass(frozen=True, slots=True)
class RenameConversationCommand:
    """Rename an existing conversation thread."""

    user: User
    conversation_id: UUID
    title: str


@dataclass(frozen=True, slots=True)
class DeleteConversationCommand:
    """Delete a conversation thread."""

    user: User
    conversation_id: UUID


@dataclass(frozen=True, slots=True)
class SendMessageCommand:
    """Send a user message through the Adèle pipeline."""

    user: User
    conversation_id: UUID
    payload: MessageCreateRequest


@dataclass(frozen=True, slots=True)
class StreamMessageCommand:
    """Stream a user message through the Adèle pipeline as SSE events."""

    user: User
    conversation_id: UUID
    payload: MessageCreateRequest
