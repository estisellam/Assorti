"""Conversation data access layer."""

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import Select, func, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConversationNotFoundError
from app.models.ai_conversation import AIConversation
from app.models.ai_message import AIMessage


@dataclass(frozen=True)
class ConversationRecord:
    """Conversation row enriched with message count for list views."""

    conversation: AIConversation
    message_count: int


def build_list_conversations_statement(
    user_id: UUID,
    *,
    page: int,
    page_size: int,
) -> Select[tuple[AIConversation, int]]:
    """Build the paginated conversation list query.

    Uses a correlated scalar subquery for message counts instead of JOIN +
    GROUP BY. SQL Server rejects selecting non-grouped columns when only the
    primary key is grouped (error 8120); SQLite is more permissive. The
    subquery form is valid on both dialects.
    """
    message_count = (
        select(func.count(AIMessage.id))
        .where(AIMessage.conversation_id == AIConversation.id)
        .correlate_except(AIMessage)
        .scalar_subquery()
        .label("message_count")
    )
    return (
        select(AIConversation, message_count)
        .where(AIConversation.user_id == user_id)
        .order_by(AIConversation.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )


class ConversationRepository:
    """Repository for AI conversation persistence operations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_by_user(
        self,
        user_id: UUID,
        *,
        page: int,
        page_size: int,
    ) -> list[ConversationRecord]:
        """Return paginated conversations owned by a user."""
        statement = build_list_conversations_statement(
            user_id,
            page=page,
            page_size=page_size,
        )
        rows = self._session.execute(statement).all()
        return [
            ConversationRecord(
                conversation=conversation,
                message_count=int(count or 0),
            )
            for conversation, count in rows
        ]

    def count_by_user(self, user_id: UUID) -> int:
        """Return the number of conversations owned by a user."""
        statement = (
            select(func.count())
            .select_from(AIConversation)
            .where(AIConversation.user_id == user_id)
        )
        return int(self._session.scalar(statement) or 0)

    def get_by_id_and_user(
        self,
        conversation_id: UUID,
        user_id: UUID,
    ) -> AIConversation | None:
        """Return a conversation owned by the given user."""
        statement = (
            select(AIConversation)
            .options(selectinload(AIConversation.messages))
            .where(
                AIConversation.id == conversation_id,
                AIConversation.user_id == user_id,
            )
        )
        return self._session.scalar(statement)

    def create(self, user_id: UUID, title: str) -> AIConversation:
        """Persist a new conversation for the given user."""
        conversation = AIConversation(user_id=user_id, title=title)
        self._session.add(conversation)
        self._session.commit()
        self._session.refresh(conversation)
        return conversation

    def delete(self, conversation: AIConversation) -> None:
        """Delete a conversation and its messages."""
        self._session.delete(conversation)
        self._session.commit()

    def update_title(self, conversation: AIConversation, title: str) -> AIConversation:
        """Update the title of an existing conversation."""
        conversation.title = title.strip()
        self._session.add(conversation)
        self._touch_conversation(conversation.id)
        self._session.commit()
        self._session.refresh(conversation)
        return conversation

    def update_session_state(
        self,
        conversation: AIConversation,
        session_state: dict[str, object],
    ) -> AIConversation:
        """Persist conversation-scoped session state such as temporary garments."""
        conversation.session_state = session_state
        self._session.add(conversation)
        self._touch_conversation(conversation.id)
        self._session.commit()
        self._session.refresh(conversation)
        return conversation

    def add_message(
        self,
        conversation_id: UUID,
        *,
        role: str,
        content: str,
        structured_payload: dict | None = None,
    ) -> AIMessage:
        """Persist a message within a conversation thread."""
        self._require_conversation(conversation_id)
        message = AIMessage(
            conversation_id=conversation_id,
            role=role,
            content=content,
            structured_payload=structured_payload,
        )
        self._session.add(message)
        self._touch_conversation(conversation_id)
        self._session.commit()
        self._session.refresh(message)
        return message

    def add_message_exchange(
        self,
        conversation_id: UUID,
        *,
        user_content: str,
        assistant_content: str,
        assistant_structured_payload: dict | None = None,
    ) -> tuple[AIMessage, AIMessage]:
        """Persist a user/assistant message pair atomically."""
        self._require_conversation(conversation_id)
        user_message = AIMessage(
            conversation_id=conversation_id,
            role="user",
            content=user_content,
        )
        assistant_message = AIMessage(
            conversation_id=conversation_id,
            role="assistant",
            content=assistant_content,
            structured_payload=assistant_structured_payload,
        )
        self._session.add(user_message)
        self._session.add(assistant_message)
        self._touch_conversation(conversation_id)
        self._session.commit()
        self._session.refresh(user_message)
        self._session.refresh(assistant_message)
        return user_message, assistant_message

    def _require_conversation(self, conversation_id: UUID) -> None:
        """Ensure the conversation exists and drop any stale ORM instance."""
        if not self._conversation_exists(conversation_id):
            raise ConversationNotFoundError()
        self._expunge_conversation_if_loaded(conversation_id)

    def _conversation_exists(self, conversation_id: UUID) -> bool:
        """Return whether a conversation row still exists in the database."""
        conversation_id_value = self._session.scalar(
            select(AIConversation.id).where(AIConversation.id == conversation_id)
        )
        return conversation_id_value is not None

    def _expunge_conversation_if_loaded(self, conversation_id: UUID) -> None:
        """Remove a cached conversation instance so flush cannot update a deleted row."""
        conversation = self._session.get(AIConversation, conversation_id)
        if conversation is not None:
            self._session.expunge(conversation)

    def _touch_conversation(self, conversation_id: UUID) -> None:
        """Update the parent conversation timestamp."""
        result = self._session.execute(
            update(AIConversation)
            .where(AIConversation.id == conversation_id)
            .values(updated_at=datetime.now(timezone.utc))
        )
        if result.rowcount == 0:
            raise ConversationNotFoundError()

    def get_messages(self, conversation_id: UUID) -> list[AIMessage]:
        """Return ordered messages for a conversation."""
        statement: Select[tuple[AIMessage]] = (
            select(AIMessage)
            .where(AIMessage.conversation_id == conversation_id)
            .order_by(AIMessage.created_at.asc())
        )
        return list(self._session.scalars(statement).all())

    def list_recent_messages_by_conversation_and_user(
        self,
        conversation_id: UUID,
        user_id: UUID,
        *,
        limit: int,
    ) -> list[AIMessage]:
        """Return recent messages for a conversation owned by the user."""
        conversation = self.get_by_id_and_user(conversation_id, user_id)
        if conversation is None:
            return []
        statement = (
            select(AIMessage)
            .where(AIMessage.conversation_id == conversation_id)
            .order_by(AIMessage.created_at.desc())
            .limit(limit)
        )
        recent = list(reversed(self._session.scalars(statement).all()))
        return recent
