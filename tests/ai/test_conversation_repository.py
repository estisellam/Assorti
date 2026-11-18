"""Tests for conversation repository and service ownership rules."""

from uuid import uuid4

import pytest

from app.ai.schemas.conversation import ConversationCreate, DEFAULT_CONVERSATION_TITLE
from app.ai.services.conversation_service import ConversationService
from app.core.exceptions import ConversationNotFoundError
from app.models.user import User
from app.repositories.conversation_repository import ConversationRepository


@pytest.fixture()
def conversation_service(
    conversation_repository: ConversationRepository,
) -> ConversationService:
    """Provide a conversation service bound to the test repository."""
    return ConversationService(conversation_repository)


def test_create_conversation_uses_default_title_when_missing(
    conversation_service: ConversationService,
    primary_user: User,
) -> None:
    """Creating a conversation without a title uses the default label."""
    response = conversation_service.create_conversation(
        primary_user,
        ConversationCreate(),
    )

    assert response.title == DEFAULT_CONVERSATION_TITLE
    assert response.message_count == 0


def test_create_conversation_persists_custom_title(
    conversation_service: ConversationService,
    primary_user: User,
) -> None:
    """Creating a conversation stores the provided title."""
    response = conversation_service.create_conversation(
        primary_user,
        ConversationCreate(title="Summer wedding outfit ideas"),
    )

    assert response.title == "Summer wedding outfit ideas"


def test_list_conversations_returns_only_authenticated_user_threads(
    conversation_service: ConversationService,
    primary_user: User,
    secondary_user: User,
) -> None:
    """Users only see their own conversations in list results."""
    conversation_service.create_conversation(
        primary_user,
        ConversationCreate(title="Primary thread"),
    )
    conversation_service.create_conversation(
        secondary_user,
        ConversationCreate(title="Secondary thread"),
    )

    response = conversation_service.list_conversations(
        primary_user,
        page=1,
        page_size=20,
    )

    assert response.total == 1
    assert len(response.items) == 1
    assert response.items[0].title == "Primary thread"


def test_list_by_user_orders_by_updated_at_and_includes_message_counts(
    conversation_repository: ConversationRepository,
    primary_user: User,
) -> None:
    """List query returns message counts and newest-first order (SQLite path)."""
    older = conversation_repository.create(primary_user.id, "Older thread")
    newer = conversation_repository.create(primary_user.id, "Newer thread")
    conversation_repository.add_message(
        newer.id,
        role="user",
        content="Hello Adèle",
    )
    conversation_repository.add_message(
        newer.id,
        role="assistant",
        content="Bonjour.",
    )

    records = conversation_repository.list_by_user(
        primary_user.id,
        page=1,
        page_size=20,
    )

    assert [record.conversation.title for record in records] == [
        "Newer thread",
        "Older thread",
    ]
    assert records[0].message_count == 2
    assert records[1].message_count == 0
    assert records[0].conversation.id == newer.id
    assert records[1].conversation.id == older.id


def test_get_conversation_returns_owned_thread_with_messages(
    conversation_service: ConversationService,
    conversation_repository: ConversationRepository,
    primary_user: User,
) -> None:
    """A user can retrieve a conversation they own, including messages."""
    created = conversation_service.create_conversation(
        primary_user,
        ConversationCreate(title="Dinner party outfit"),
    )
    conversation_repository.add_message(
        created.id,
        role="user",
        content="What should I wear tonight?",
    )
    conversation_repository.add_message(
        created.id,
        role="assistant",
        content="Try your navy blazer with charcoal trousers.",
    )

    detail = conversation_service.get_conversation(primary_user, created.id)

    assert detail.title == "Dinner party outfit"
    assert len(detail.messages) == 2
    assert detail.messages[0].role == "user"
    assert detail.messages[1].role == "assistant"


def test_get_conversation_rejects_other_users_thread(
    conversation_service: ConversationService,
    primary_user: User,
    secondary_user: User,
) -> None:
    """Users cannot access conversations owned by another account."""
    created = conversation_service.create_conversation(
        secondary_user,
        ConversationCreate(title="Private thread"),
    )

    with pytest.raises(ConversationNotFoundError):
        conversation_service.get_conversation(primary_user, created.id)


def test_get_conversation_raises_when_thread_does_not_exist(
    conversation_service: ConversationService,
    primary_user: User,
) -> None:
    """Missing conversations return a not-found domain error."""
    with pytest.raises(ConversationNotFoundError):
        conversation_service.get_conversation(primary_user, uuid4())


def test_delete_conversation_removes_owned_thread(
    conversation_service: ConversationService,
    primary_user: User,
) -> None:
    """A user can delete a conversation they own."""
    created = conversation_service.create_conversation(
        primary_user,
        ConversationCreate(title="Temporary thread"),
    )

    conversation_service.delete_conversation(primary_user, created.id)

    with pytest.raises(ConversationNotFoundError):
        conversation_service.get_conversation(primary_user, created.id)


def test_delete_conversation_rejects_other_users_thread(
    conversation_service: ConversationService,
    primary_user: User,
    secondary_user: User,
) -> None:
    """Users cannot delete conversations owned by another account."""
    created = conversation_service.create_conversation(
        secondary_user,
        ConversationCreate(title="Protected thread"),
    )

    with pytest.raises(ConversationNotFoundError):
        conversation_service.delete_conversation(primary_user, created.id)

    detail = conversation_service.get_conversation(secondary_user, created.id)
    assert detail.title == "Protected thread"


def test_delete_conversation_raises_when_thread_does_not_exist(
    conversation_service: ConversationService,
    primary_user: User,
) -> None:
    """Deleting a missing conversation returns a not-found domain error."""
    with pytest.raises(ConversationNotFoundError):
        conversation_service.delete_conversation(primary_user, uuid4())


def test_add_message_exchange_raises_when_conversation_missing(
    conversation_repository: ConversationRepository,
) -> None:
    """Persisting messages for a missing conversation raises not-found."""
    with pytest.raises(ConversationNotFoundError):
        conversation_repository.add_message_exchange(
            uuid4(),
            user_content="Hello",
            assistant_content="Hi there.",
        )


def test_add_message_exchange_raises_when_conversation_deleted_after_load(
    conversation_repository: ConversationRepository,
    primary_user: User,
) -> None:
    """A conversation deleted after being loaded must not cause a stale update."""
    conversation = conversation_repository.create(primary_user.id, "Temporary thread")
    loaded = conversation_repository.get_by_id_and_user(conversation.id, primary_user.id)
    assert loaded is not None

    conversation_repository.delete(conversation)

    with pytest.raises(ConversationNotFoundError):
        conversation_repository.add_message_exchange(
            conversation.id,
            user_content="Still here?",
            assistant_content="This thread is gone.",
        )


def test_update_conversation_title_persists_new_name(
    conversation_service: ConversationService,
    primary_user: User,
) -> None:
    """Renaming a conversation updates the stored title."""
    created = conversation_service.create_conversation(
        primary_user,
        ConversationCreate(title=DEFAULT_CONVERSATION_TITLE),
    )

    updated = conversation_service.update_conversation(
        primary_user,
        created.id,
        title="Summer Wedding Outfit",
    )

    assert updated.title == "Summer Wedding Outfit"
    detail = conversation_service.get_conversation(primary_user, created.id)
    assert detail.title == "Summer Wedding Outfit"
