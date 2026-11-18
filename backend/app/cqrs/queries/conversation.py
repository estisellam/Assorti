"""AI conversation read-side CQRS queries."""

from dataclasses import dataclass
from uuid import UUID

from app.models.user import User


@dataclass(frozen=True, slots=True)
class ListConversationsQuery:
    """List conversation threads for the authenticated user."""

    user: User
    page: int = 1
    page_size: int = 20


@dataclass(frozen=True, slots=True)
class GetConversationQuery:
    """Return a conversation with messages."""

    user: User
    conversation_id: UUID
