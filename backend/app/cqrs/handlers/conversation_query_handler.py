"""Conversation query handlers delegating to ConversationService."""

from app.ai.schemas.conversation import (
    ConversationDetailResponse,
    ConversationListResponse,
)
from app.ai.services.conversation_service import ConversationService
from app.cqrs.queries.conversation import GetConversationQuery, ListConversationsQuery


class ListConversationsQueryHandler:
    """Handle ListConversationsQuery via the conversation service."""

    def __init__(self, conversation_service: ConversationService) -> None:
        self._conversation_service = conversation_service

    def handle(self, query: ListConversationsQuery) -> ConversationListResponse:
        """List conversation threads."""
        return self._conversation_service.list_conversations(
            query.user,
            page=query.page,
            page_size=query.page_size,
        )


class GetConversationQueryHandler:
    """Handle GetConversationQuery via the conversation service."""

    def __init__(self, conversation_service: ConversationService) -> None:
        self._conversation_service = conversation_service

    def handle(self, query: GetConversationQuery) -> ConversationDetailResponse:
        """Return a conversation with messages."""
        return self._conversation_service.get_conversation(
            query.user,
            query.conversation_id,
        )
