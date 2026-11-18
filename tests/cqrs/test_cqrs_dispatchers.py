"""Tests for CQRS dispatchers."""

import pytest
from app.cqrs.commands.clothing import (
    CreateClothingCommand,
    DeleteClothingCommand,
    FavoriteClothingCommand,
    ToggleFavoriteCommand,
    UpdateClothingCommand,
)
from app.cqrs.commands.outfit import CreateOutfitCommand, SaveOutfitCommand
from app.cqrs.dispatchers.command_dispatcher import CommandDispatcher
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher
from app.cqrs.handlers.analytics_query_handler import GetDashboardAnalyticsQueryHandler
from app.cqrs.handlers.clothing_command_handler import (
    CreateClothingCommandHandler,
    DeleteClothingCommandHandler,
    ToggleFavoriteCommandHandler,
    UpdateClothingCommandHandler,
)
from app.cqrs.handlers.clothing_query_handler import (
    GetClothingQueryHandler,
    GetWardrobeQueryHandler,
    SearchClothingQueryHandler,
)
from app.cqrs.handlers.outfit_command_handler import SaveOutfitCommandHandler
from app.cqrs.handlers.outfit_query_handler import (
    GetOutfitQueryHandler,
    GetOutfitsQueryHandler,
)
from app.cqrs.queries.analytics import GetDashboardAnalyticsQuery
from app.cqrs.queries.clothing import (
    GetClothingQuery,
    GetWardrobeQuery,
    SearchClothingQuery,
)
from app.cqrs.queries.outfit import GetOutfitQuery, GetOutfitsQuery
from app.repositories.clothing_item_repository import ClothingItemFilters
from app.schemas.clothing_item import ClothingItemCreate, ClothingItemSort
from app.schemas.outfit import OutfitCreate


@pytest.fixture()
def command_dispatcher(
    clothing_item_service,
    outfit_service,
) -> CommandDispatcher:
    """Provide a command dispatcher with clothing/outfit handlers registered."""
    dispatcher = CommandDispatcher()
    dispatcher.register(
        CreateClothingCommand,
        CreateClothingCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        UpdateClothingCommand,
        UpdateClothingCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        DeleteClothingCommand,
        DeleteClothingCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        ToggleFavoriteCommand,
        ToggleFavoriteCommandHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        CreateOutfitCommand,
        SaveOutfitCommandHandler(outfit_service).handle,
    )
    return dispatcher


@pytest.fixture()
def query_dispatcher(
    clothing_item_service,
    outfit_service,
    clothing_item_repository,
    outfit_repository,
) -> QueryDispatcher:
    """Provide a query dispatcher with clothing/outfit/analytics handlers."""
    from app.ai.cache.wardrobe_version import WardrobeVersionService
    from app.ai.wardrobe_index.cache import WardrobeIndexCache
    from app.ai.wardrobe_index.provider import CachedOutfitWardrobeProvider

    wardrobe_provider = CachedOutfitWardrobeProvider(
        clothing_item_repository=clothing_item_repository,
        wardrobe_version_service=WardrobeVersionService(
            clothing_item_repository=clothing_item_repository,
            outfit_repository=outfit_repository,
        ),
        wardrobe_index_cache=WardrobeIndexCache(),
    )
    dispatcher = QueryDispatcher()
    dispatcher.register(
        GetWardrobeQuery,
        GetWardrobeQueryHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        GetClothingQuery,
        GetClothingQueryHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        SearchClothingQuery,
        SearchClothingQueryHandler(clothing_item_service).handle,
    )
    dispatcher.register(
        GetOutfitsQuery,
        GetOutfitsQueryHandler(outfit_service).handle,
    )
    dispatcher.register(
        GetOutfitQuery,
        GetOutfitQueryHandler(outfit_service).handle,
    )
    dispatcher.register(
        GetDashboardAnalyticsQuery,
        GetDashboardAnalyticsQueryHandler(
            wardrobe_provider,
            clothing_item_repository,
            outfit_repository,
        ).handle,
    )
    return dispatcher


def test_create_clothing_command_delegates_to_service(
    command_dispatcher: CommandDispatcher,
    primary_user,
    category,
) -> None:
    """CreateClothingCommand should persist through the clothing item service."""
    payload = ClothingItemCreate(
        name="White Shirt",
        category_id=category.id,
        color="white",
    )
    response = command_dispatcher.execute(
        CreateClothingCommand(user=primary_user, payload=payload)
    )
    assert response.name == "White Shirt"


def test_get_wardrobe_query_returns_items(
    query_dispatcher: QueryDispatcher,
    primary_user,
) -> None:
    """GetWardrobeQuery should return the user's wardrobe listing."""
    result = query_dispatcher.execute(
        GetWardrobeQuery(
            user=primary_user,
            filters=ClothingItemFilters(),
            sort=ClothingItemSort.NEWEST,
        )
    )
    assert result.total >= 0


def test_search_clothing_query_with_filters(
    query_dispatcher: QueryDispatcher,
    primary_user,
) -> None:
    """SearchClothingQuery should accept filter objects."""
    result = query_dispatcher.execute(
        SearchClothingQuery(
            user=primary_user,
            filters=ClothingItemFilters(favorites_only=True),
            sort=ClothingItemSort.NEWEST,
        )
    )
    assert result.total >= 0


def test_favorite_clothing_command(
    command_dispatcher: CommandDispatcher,
    primary_user,
    category,
) -> None:
    """FavoriteClothingCommand should mark an item as favorite."""
    created = command_dispatcher.execute(
        CreateClothingCommand(
            user=primary_user,
            payload=ClothingItemCreate(
                name="Loafers",
                category_id=category.id,
                color="brown",
            ),
        )
    )
    favorited = command_dispatcher.execute(
        FavoriteClothingCommand(user=primary_user, item_id=created.id)
    )
    assert favorited.is_favorite is True


def test_save_outfit_command(
    command_dispatcher: CommandDispatcher,
    primary_user,
) -> None:
    """SaveOutfitCommand should create an outfit through the outfit service."""
    response = command_dispatcher.execute(
        SaveOutfitCommand(
            user=primary_user,
            payload=OutfitCreate(name="Office Look", occasion="work"),
        )
    )
    assert response.name == "Office Look"


def test_get_dashboard_analytics_query(
    query_dispatcher: QueryDispatcher,
    primary_user,
) -> None:
    """GetDashboardAnalyticsQuery should return analytics payload."""
    result = query_dispatcher.execute(
        GetDashboardAnalyticsQuery(user_id=primary_user.id)
    )
    assert result.total_items >= 0
