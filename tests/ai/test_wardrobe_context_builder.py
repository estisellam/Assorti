"""Unit tests for WardrobeContextBuilder."""

from uuid import UUID

import pytest

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.item_evaluation import ItemEvaluationMetadata
from app.ai.schemas.wardrobe_context import ContextRequestOptions, WardrobeContextRequest
from app.ai.services.learned_preferences_provider import PlaceholderLearnedPreferencesProvider
from app.ai.services.wardrobe_context_builder import WardrobeContextBuilder
from app.ai.style_knowledge.provider import StyleKnowledgeProvider
from app.core.exceptions import ConversationNotFoundError
from app.core.security import hash_password
from app.models.category import Category
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.outfit_repository import OutfitRepository
from app.repositories.user_repository import UserRepository
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.services.calendar_event_service import CalendarEventService


TOPS_CATEGORY_ID = UUID("11111111-1111-4111-8111-111111111101")
BOTTOMS_CATEGORY_ID = UUID("11111111-1111-4111-8111-111111111102")


@pytest.fixture()
def builder(db_session) -> WardrobeContextBuilder:
    """Provide a wardrobe context builder bound to the test database."""
    return WardrobeContextBuilder(
        user_repository=UserRepository(db_session),
        clothing_item_repository=ClothingItemRepository(db_session),
        outfit_repository=OutfitRepository(db_session),
        conversation_repository=ConversationRepository(db_session),
        style_knowledge_provider=StyleKnowledgeProvider(),
        learned_preferences_provider=PlaceholderLearnedPreferencesProvider(),
        calendar_event_service=CalendarEventService(
            CalendarEventRepository(db_session),
            OutfitRepository(db_session),
        ),
    )


@pytest.fixture()
def seeded_users(db_session, user_repository: UserRepository) -> tuple[object, object]:
    """Create two users with isolated wardrobe data."""
    db_session.add(
        Category(
            id=TOPS_CATEGORY_ID,
            name="Tops",
            slug="tops-test",
            sort_order=1,
            is_system=True,
        )
    )
    db_session.add(
        Category(
            id=BOTTOMS_CATEGORY_ID,
            name="Bottoms",
            slug="bottoms-test",
            sort_order=2,
            is_system=True,
        )
    )
    db_session.commit()

    primary = user_repository.create(
        email="context-primary@example.com",
        password_hash=hash_password("password123"),
        display_name="Primary User",
    )
    primary.style_preferences = {
        "favorite_styles": ["minimal"],
        "favorite_colors": ["navy"],
    }
    db_session.commit()

    secondary = user_repository.create(
        email="context-secondary@example.com",
        password_hash=hash_password("password123"),
        display_name="Secondary User",
    )
    db_session.commit()

    clothing_repo = ClothingItemRepository(db_session)
    clothing_repo.create(
        primary.id,
        {
            "category_id": TOPS_CATEGORY_ID,
            "name": "Primary Navy Tee",
            "color": "navy",
            "season": "Summer",
            "occasion": "Casual",
            "is_favorite": True,
            "tags": ["minimal"],
        },
    )
    clothing_repo.create(
        secondary.id,
        {
            "category_id": TOPS_CATEGORY_ID,
            "name": "Secondary Red Tee",
            "color": "red",
            "season": "Summer",
            "occasion": "Casual",
            "is_favorite": False,
        },
    )
    return primary, secondary


def test_context_contains_only_authenticated_user_items(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
) -> None:
    """Wardrobe items belong exclusively to the authenticated user."""
    primary, _ = seeded_users
    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.SHOPPING_RECOMMENDATION,
        )
    )

    assert len(context.wardrobe_items) == 1
    assert context.wardrobe_items[0].name == "Primary Navy Tee"


def test_cross_user_conversation_history_is_rejected(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
    conversation_repository: ConversationRepository,
) -> None:
    """Conversation history cannot be loaded for another user's thread."""
    primary, secondary = seeded_users
    conversation = conversation_repository.create(secondary.id, "Private thread")
    conversation_repository.add_message(
        conversation.id,
        role="user",
        content="Secret styling question",
    )

    with pytest.raises(ConversationNotFoundError):
        builder.build(
            WardrobeContextRequest(
                authenticated_user_id=primary.id,
                intent=AdelleIntent.STYLE_QUESTION,
                conversation_id=conversation.id,
            )
        )


def test_outfit_intent_receives_filtered_relevant_items(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
    db_session,
) -> None:
    """Outfit recommendations receive bounded, filtered wardrobe items."""
    primary, _ = seeded_users
    clothing_repo = ClothingItemRepository(db_session)
    for index in range(10):
        clothing_repo.create(
            primary.id,
            {
                "category_id": BOTTOMS_CATEGORY_ID,
                "name": f"Bottom {index}",
                "color": "beige",
                "season": "Summer",
                "occasion": "Casual",
                "is_favorite": index == 0,
            },
        )

    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            requested_season="Summer",
            requested_occasion="Casual",
            options=ContextRequestOptions(max_relevant_items=5),
        )
    )

    assert len(context.wardrobe_items) <= 5
    assert all(item.season == "Summer" for item in context.wardrobe_items if item.season)


def test_style_question_receives_minimal_context(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
) -> None:
    """Style Q&A excludes full wardrobe payloads."""
    primary, _ = seeded_users
    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.STYLE_QUESTION,
            requested_style="Quiet Luxury",
            options=ContextRequestOptions(include_style_knowledge=True),
        )
    )
    payload = context.to_llm_payload()

    assert "style_knowledge" in payload
    assert "wardrobe_items" not in payload
    assert context.wardrobe_items == []


def test_requested_style_is_preserved_over_learned_preferences(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
) -> None:
    """Explicit requested style outranks learned and stored styles."""
    primary, _ = seeded_users
    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            requested_style="Streetwear",
        )
    )

    assert context.user_preferences.requested_style == "streetwear"
    assert context.user_preferences.style_rankings[0].style_id == "streetwear"
    assert context.user_preferences.style_rankings[0].source == "requested"
    assert "minimal" in context.user_preferences.favorite_styles


def test_relevant_color_harmony_rules_are_selected(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
) -> None:
    """Color harmony knowledge is filtered to relevant palette entries."""
    primary, _ = seeded_users
    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            requested_style="Business",
            options=ContextRequestOptions(include_style_knowledge=True),
        )
    )

    assert context.style_knowledge is not None
    assert context.style_knowledge.color_harmonies
    harmony_names = {entry.name for entry in context.style_knowledge.color_harmonies}
    assert "Cool Contrast" in harmony_names or "Neutral Base" in harmony_names


def test_empty_wardrobe_returns_valid_context(
    builder: WardrobeContextBuilder,
    user_repository: UserRepository,
) -> None:
    """An empty wardrobe still produces a valid context object."""
    user = user_repository.create(
        email="empty-wardrobe@example.com",
        password_hash=hash_password("password123"),
        display_name="Empty Wardrobe User",
    )
    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=user.id,
            intent=AdelleIntent.WARDROBE_ANALYSIS,
        )
    )

    assert context.wardrobe_summary.total_items == 0
    assert context.category_breakdown == []
    assert context.wardrobe_items == []


def test_item_evaluation_metadata_is_included(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
) -> None:
    """Item evaluation metadata is attached safely to the context."""
    primary, _ = seeded_users
    metadata = ItemEvaluationMetadata(
        category="Outerwear",
        color="Navy",
        season="Autumn",
        description="Structured wool blazer",
    )
    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.ITEM_EVALUATION,
            item_evaluation_metadata=metadata,
        )
    )

    assert context.item_evaluation_metadata == metadata
    payload = context.to_llm_payload()
    assert payload["item_evaluation_metadata"]["color"] == "Navy"


def test_data_minimization_removes_personal_fields(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
) -> None:
    """LLM payload excludes personal and authentication fields."""
    primary, _ = seeded_users
    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.WARDROBE_ANALYSIS,
        )
    )
    payload = context.to_llm_payload()

    assert "email" not in payload
    assert "password_hash" not in payload
    assert "jwt" not in payload


def test_learned_preferences_are_placeholder_defaults(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
) -> None:
    """Learned preference fields are present but placeholder until persistence exists."""
    primary, _ = seeded_users
    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.SHOPPING_RECOMMENDATION,
        )
    )

    assert context.learned_preferences.is_placeholder is True
    assert context.learned_preferences.source == "placeholder"
    assert context.learned_preferences.liked_outfit_styles == []


def test_repository_limits_are_respected(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
    db_session,
) -> None:
    """Context assembly respects configured repository limits."""
    primary, _ = seeded_users
    clothing_repo = ClothingItemRepository(db_session)
    for index in range(15):
        clothing_repo.create(
            primary.id,
            {
                "category_id": TOPS_CATEGORY_ID,
                "name": f"Tee {index}",
                "color": "white",
                "is_favorite": False,
            },
        )

    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.SHOPPING_RECOMMENDATION,
            options=ContextRequestOptions(max_relevant_items=4),
        )
    )

    assert len(context.wardrobe_items) <= 4


def test_temporal_query_attaches_scheduled_calendar_event(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
) -> None:
    """Tomorrow/today queries attach the matching calendar event to consultation context."""
    from datetime import datetime, timedelta, timezone

    from app.schemas.calendar_event import CalendarEventCreate

    primary, _ = seeded_users
    tomorrow = datetime.now(timezone.utc) + timedelta(days=1)
    created = builder._calendar_event_service.create_event(
        primary,
        CalendarEventCreate(
            title="Board dinner",
            starts_at=tomorrow,
            occasion="Work",
            dress_code="Business formal",
            location="Midtown",
        ),
    )

    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_message="What should I wear tomorrow?",
        )
    )

    assert context.calendar_event is not None
    assert context.calendar_event.event_id == created.id
    assert context.calendar_event.event_title == "Board dinner"
    assert context.calendar_event.occasion == "Work"
    assert context.calendar_event.dress_code == "Business formal"
    assert context.calendar_event.event_date == tomorrow.date()
    assert context.user_preferences.requested_occasion == "Work"
    payload = context.to_llm_payload()
    assert payload["calendar_event"]["event_title"] == "Board dinner"
    assert "Scheduled Events for" in context.scheduled_events_prompt()


def test_temporal_query_attaches_all_events_for_day(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
) -> None:
    """Multiple events on the same day are all injected into styling context."""
    from datetime import datetime, timedelta, timezone

    from app.schemas.calendar_event import CalendarEventCreate

    primary, _ = seeded_users
    tomorrow = datetime.now(timezone.utc) + timedelta(days=1)
    builder._calendar_event_service.create_event(
        primary,
        CalendarEventCreate(
            title="Gym workout",
            starts_at=tomorrow.replace(hour=7, minute=0),
            occasion="Fitness",
        ),
    )
    builder._calendar_event_service.create_event(
        primary,
        CalendarEventCreate(
            title="Business meeting",
            starts_at=tomorrow.replace(hour=14, minute=0),
            occasion="Work",
            dress_code="Business formal",
        ),
    )

    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_message="Build me an outfit for tomorrow",
        )
    )

    assert len(context.scheduled_events) == 2
    assert context.calendar_event is not None
    assert context.calendar_event.event_title == "Gym workout"
    prompt = context.scheduled_events_prompt()
    assert "Gym workout" in prompt
    assert "Business meeting" in prompt
    assert "Occasion Type: Sport" in prompt
    assert "Occasion Type: Formal" in prompt


def test_hebrew_temporal_query_attaches_todays_event(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
) -> None:
    """Hebrew 'היום' resolves today's scheduled event."""
    from datetime import datetime, timezone

    from app.schemas.calendar_event import CalendarEventCreate

    primary, _ = seeded_users
    created = builder._calendar_event_service.create_event(
        primary,
        CalendarEventCreate(
            title="Gallery opening",
            starts_at=datetime.now(timezone.utc),
            occasion="Evening",
            dress_code="Cocktail",
        ),
    )

    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_message="מה ללבוש היום",
        )
    )

    assert context.calendar_event is not None
    assert context.calendar_event.event_id == created.id
    assert context.calendar_event.event_title == "Gallery opening"
    assert context.calendar_event.occasion == "Evening"
    assert context.calendar_event.dress_code == "Cocktail"


def test_non_temporal_message_does_not_attach_calendar_event(
    builder: WardrobeContextBuilder,
    seeded_users: tuple[object, object],
) -> None:
    """Calendar events are ignored unless the user message is temporal."""
    from datetime import datetime, timedelta, timezone

    from app.schemas.calendar_event import CalendarEventCreate

    primary, _ = seeded_users
    builder._calendar_event_service.create_event(
        primary,
        CalendarEventCreate(
            title="Client dinner",
            starts_at=datetime.now(timezone.utc) + timedelta(days=1),
            occasion="Work",
        ),
    )

    context = builder.build(
        WardrobeContextRequest(
            authenticated_user_id=primary.id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_message="Build me an outfit",
        )
    )

    assert context.calendar_event is None
    assert context.user_preferences.requested_occasion is None
