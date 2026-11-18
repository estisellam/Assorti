"""Conversation command handlers delegating to ConversationService / AdelleService."""

from collections.abc import Iterator

from app.ai.schemas.conversation import ConversationSummaryResponse
from app.ai.schemas.message import SendMessageResponse
from app.ai.services.adelle_service import AdelleService
from app.ai.services.conversation_service import ConversationService
from app.ai.streaming import AdelleStreamEvent
from app.cqrs.commands.conversation import (
    CreateConversationCommand,
    DeleteConversationCommand,
    RenameConversationCommand,
    SendMessageCommand,
    StreamMessageCommand,
)


class CreateConversationCommandHandler:
    """Handle CreateConversationCommand via the conversation service."""

    def __init__(self, conversation_service: ConversationService) -> None:
        self._conversation_service = conversation_service

    def handle(self, command: CreateConversationCommand) -> ConversationSummaryResponse:
        """Create a conversation thread."""
        return self._conversation_service.create_conversation(
            command.user,
            command.payload,
        )


class RenameConversationCommandHandler:
    """Handle RenameConversationCommand via the conversation service."""

    def __init__(self, conversation_service: ConversationService) -> None:
        self._conversation_service = conversation_service

    def handle(self, command: RenameConversationCommand) -> ConversationSummaryResponse:
        """Rename a conversation thread."""
        return self._conversation_service.update_conversation(
            command.user,
            command.conversation_id,
            title=command.title,
        )


class DeleteConversationCommandHandler:
    """Handle DeleteConversationCommand via the conversation service."""

    def __init__(self, conversation_service: ConversationService) -> None:
        self._conversation_service = conversation_service

    def handle(self, command: DeleteConversationCommand) -> None:
        """Delete a conversation thread."""
        self._conversation_service.delete_conversation(
            command.user,
            command.conversation_id,
        )


class SendMessageCommandHandler:
    """Handle SendMessageCommand via AdelleService (AI pipeline unchanged)."""

    def __init__(self, adelle_service: AdelleService) -> None:
        self._adelle_service = adelle_service

    def handle(self, command: SendMessageCommand) -> SendMessageResponse:
        """Send a message through the Adèle orchestration pipeline."""
        return self._adelle_service.send_message(
            command.user,
            command.conversation_id,
            command.payload,
        )


class StreamMessageCommandHandler:
    """Handle StreamMessageCommand via AdelleService streaming pipeline."""

    def __init__(self, adelle_service: AdelleService) -> None:
        self._adelle_service = adelle_service

    def handle(self, command: StreamMessageCommand) -> Iterator[AdelleStreamEvent]:
        """Stream a message through the Adèle orchestration pipeline."""
        return self._adelle_service.stream_message(
            command.user,
            command.conversation_id,
            command.payload,
        )
