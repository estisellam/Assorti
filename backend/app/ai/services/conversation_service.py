"""Conversation business logic for Adèle."""

from uuid import UUID

from uuid import UUID

from app.ai.schemas.conversation import (
    DEFAULT_CONVERSATION_TITLE,
    ConversationCreate,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationSummaryResponse,
)
from app.ai.schemas.message import MessageResponse
from app.core.exceptions import ConversationNotFoundError
from app.events.types import EventType
from app.models.ai_conversation import AIConversation
from app.models.user import User
from app.repositories.conversation_repository import ConversationRepository
from app.services.event_store_service import EventStoreService


class ConversationService:
    """Service for Adèle conversation CRUD operations."""

    def __init__(
        self,
        conversation_repository: ConversationRepository,
        event_store: EventStoreService | None = None,
    ) -> None:
        self._conversation_repository = conversation_repository
        self._event_store = event_store

    def list_conversations(
        self,
        user: User,
        *,
        page: int,
        page_size: int,
    ) -> ConversationListResponse:
        """Return paginated conversations for the authenticated user."""
        records = self._conversation_repository.list_by_user(
            user.id,
            page=page,
            page_size=page_size,
        )
        total = self._conversation_repository.count_by_user(user.id)
        items = [
            self._to_summary(record.conversation, message_count=record.message_count)
            for record in records
        ]
        return ConversationListResponse.build(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_conversation(
        self,
        user: User,
        conversation_id: UUID,
    ) -> ConversationDetailResponse:
        """Return a conversation owned by the authenticated user."""
        conversation = self._get_owned_conversation(user.id, conversation_id)
        return self._to_detail(conversation)

    def create_conversation(
        self,
        user: User,
        payload: ConversationCreate,
    ) -> ConversationSummaryResponse:
        """Create a conversation for the authenticated user."""
        title = self._resolve_title(payload.title)
        conversation = self._conversation_repository.create(user.id, title)
        self._append_event(
            user_id=user.id,
            conversation=conversation,
            event_type=EventType.CONVERSATION_STARTED,
        )
        return self._to_summary(conversation, message_count=0)

    def delete_conversation(self, user: User, conversation_id: UUID) -> None:
        """Delete a conversation owned by the authenticated user."""
        conversation = self._get_owned_conversation(user.id, conversation_id)
        self._conversation_repository.delete(conversation)

    def update_conversation(
        self,
        user: User,
        conversation_id: UUID,
        *,
        title: str,
    ) -> ConversationSummaryResponse:
        """Rename a conversation owned by the authenticated user."""
        conversation = self._get_owned_conversation(user.id, conversation_id)
        normalized = title.strip()
        if not normalized:
            raise ValueError("Conversation title cannot be empty.")
        updated = self._conversation_repository.update_title(conversation, normalized)
        self._append_event(
            user_id=user.id,
            conversation=updated,
            event_type=EventType.CONVERSATION_RENAMED,
            payload={"title": updated.title},
        )
        message_count = len(self._conversation_repository.get_messages(updated.id))
        return self._to_summary(updated, message_count=message_count)

    def _get_owned_conversation(
        self,
        user_id: UUID,
        conversation_id: UUID,
    ) -> AIConversation:
        conversation = self._conversation_repository.get_by_id_and_user(
            conversation_id,
            user_id,
        )
        if conversation is None:
            raise ConversationNotFoundError()
        return conversation

    @staticmethod
    def _resolve_title(title: str | None) -> str:
        if title is None:
            return DEFAULT_CONVERSATION_TITLE
        normalized = title.strip()
        return normalized or DEFAULT_CONVERSATION_TITLE

    @staticmethod
    def _to_summary(
        conversation: AIConversation,
        *,
        message_count: int,
    ) -> ConversationSummaryResponse:
        return ConversationSummaryResponse(
            id=conversation.id,
            title=conversation.title or DEFAULT_CONVERSATION_TITLE,
            message_count=message_count,
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
        )

    def _to_detail(self, conversation: AIConversation) -> ConversationDetailResponse:
        return ConversationDetailResponse(
            id=conversation.id,
            title=conversation.title or DEFAULT_CONVERSATION_TITLE,
            messages=[
                self._to_message_response(message)
                for message in conversation.messages
            ],
            created_at=conversation.created_at,
            updated_at=conversation.updated_at,
        )

    @staticmethod
    def _to_message_response(message: object) -> MessageResponse:
        from app.ai.schemas.structured_response import AdelleStructuredResponse
        from app.models.ai_message import AIMessage

        assert isinstance(message, AIMessage)
        structured_payload = None
        if message.structured_payload is not None:
            structured_payload = AdelleStructuredResponse.model_validate(
                message.structured_payload
            )
        return MessageResponse(
            id=message.id,
            role=message.role,
            content=message.content,
            structured_payload=structured_payload,
            created_at=message.created_at,
        )

    def _append_event(
        self,
        *,
        user_id: UUID,
        conversation: AIConversation,
        event_type: str,
        payload: dict | None = None,
    ) -> None:
        if self._event_store is None:
            return
        event_payload = {
            "id": str(conversation.id),
            "title": conversation.title,
        }
        if payload:
            event_payload.update(payload)
        self._event_store.append(
            aggregate_type="Conversation",
            aggregate_id=conversation.id,
            event_type=event_type,
            user_id=user_id,
            payload=event_payload,
        )
