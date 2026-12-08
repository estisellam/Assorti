"""Adèle conversation API controllers (MVC Controller layer).

Routes validate HTTP input, dispatch CQRS commands/queries, and return
response schemas. Business logic remains in ConversationService / AdelleService.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse

from app.core.rate_limit import limit

from app.ai.schemas.conversation import (
    ConversationCreate,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationSummaryResponse,
    ConversationUpdate,
)
from app.ai.schemas.message import MessageCreateRequest, SendMessageResponse
from app.ai.streaming import CancellableStreamingResponse, iter_sse_bytes
from app.core.dependencies import (
    CurrentUser,
    get_command_dispatcher,
    get_query_dispatcher,
    require_terms_accepted,
)
from app.cqrs.commands.conversation import (
    CreateConversationCommand,
    DeleteConversationCommand,
    RenameConversationCommand,
    SendMessageCommand,
    StreamMessageCommand,
)
from app.cqrs.dispatchers.command_dispatcher import CommandDispatcher
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher
from app.cqrs.queries.conversation import GetConversationQuery, ListConversationsQuery

router = APIRouter(
    prefix="/conversations",
    tags=["conversations"],
    dependencies=[Depends(require_terms_accepted)],
)

DEFAULT_PAGE = 1
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


@router.get(
    "",
    response_model=ConversationListResponse,
    summary="List conversations for the authenticated user",
)
def list_conversations(
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
    page: Annotated[int, Query(ge=1)] = DEFAULT_PAGE,
    page_size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
) -> ConversationListResponse:
    """Return the authenticated user's conversation threads."""
    return query_dispatcher.execute(
        ListConversationsQuery(user=current_user, page=page, page_size=page_size)
    )


@router.post(
    "",
    response_model=ConversationSummaryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a conversation",
)
def create_conversation(
    payload: ConversationCreate,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> ConversationSummaryResponse:
    """Start a new conversation thread with Adèle."""
    return command_dispatcher.execute(
        CreateConversationCommand(user=current_user, payload=payload)
    )


@router.get(
    "/{conversation_id}",
    response_model=ConversationDetailResponse,
    summary="Get a conversation with messages",
)
def get_conversation(
    conversation_id: UUID,
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
) -> ConversationDetailResponse:
    """Return a conversation owned by the authenticated user."""
    return query_dispatcher.execute(
        GetConversationQuery(user=current_user, conversation_id=conversation_id)
    )


@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a conversation",
)
def delete_conversation(
    conversation_id: UUID,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> None:
    """Delete a conversation owned by the authenticated user."""
    command_dispatcher.execute(
        DeleteConversationCommand(user=current_user, conversation_id=conversation_id)
    )


@router.patch(
    "/{conversation_id}",
    response_model=ConversationSummaryResponse,
    summary="Rename a conversation",
)
def update_conversation(
    conversation_id: UUID,
    payload: ConversationUpdate,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> ConversationSummaryResponse:
    """Update a conversation owned by the authenticated user."""
    return command_dispatcher.execute(
        RenameConversationCommand(
            user=current_user,
            conversation_id=conversation_id,
            title=payload.title,
        )
    )


@router.post(
    "/{conversation_id}/messages",
    response_model=SendMessageResponse,
    dependencies=[Depends(limit("chat_stream", 30, 60))],
    summary="Send a message to Adèle",
)
def send_message(
    conversation_id: UUID,
    payload: MessageCreateRequest,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> SendMessageResponse:
    """Send a user message and receive Adèle's structured stylist response."""
    return command_dispatcher.execute(
        SendMessageCommand(
            user=current_user,
            conversation_id=conversation_id,
            payload=payload,
        )
    )


@router.post(
    "/{conversation_id}/chat/stream",
    dependencies=[Depends(limit("chat_stream", 30, 60))],
    summary="Stream a chat reply from Adèle (SSE)",
)
def stream_chat(
    conversation_id: UUID,
    payload: MessageCreateRequest,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> StreamingResponse:
    """Send a user message and stream Adèle's reply as server-sent events."""
    events = command_dispatcher.execute(
        StreamMessageCommand(
            user=current_user,
            conversation_id=conversation_id,
            payload=payload,
        )
    )
    return CancellableStreamingResponse(
        iter_sse_bytes(events),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post(
    "/{conversation_id}/chat/cancel",
    summary="Stop an in-progress Adèle generation",
)
def cancel_chat(
    conversation_id: UUID,
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
    request_id: Annotated[str | None, Query()] = None,
) -> dict[str, bool]:
    """Cancel the active generation for this conversation without treating it as an error."""
    query_dispatcher.execute(GetConversationQuery(user=current_user, conversation_id=conversation_id))
    from app.ai.cancellation import cancel_conversation_request

    cancel_conversation_request(conversation_id, request_id)
    return {"cancelled": True}
