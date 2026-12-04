"""Regression tests proving business API routes flow through CQRS."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from app.main import app
from fastapi.routing import APIRoute

REPO_ROOT = Path(__file__).resolve().parents[2]
API_MODULES = (
    REPO_ROOT / "backend" / "app" / "api",
    REPO_ROOT / "backend" / "app" / "ai" / "routers",
)

CQRS_EXEMPT_PATH_SUFFIXES = ("/health",)


def _business_api_routes() -> list[APIRoute]:
    """Return FastAPI routes that must use CQRS."""
    routes: list[APIRoute] = []
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        if any(route.path.endswith(suffix) for suffix in CQRS_EXEMPT_PATH_SUFFIXES):
            continue
        if "/openapi" in route.path or route.path in {"/docs", "/redoc"}:
            continue
        routes.append(route)
    return routes


def test_business_routes_depend_on_cqrs_dispatchers() -> None:
    """Every business endpoint must accept a CQRS dispatcher parameter."""
    failures: list[str] = []
    for route in _business_api_routes():
        code = route.endpoint.__code__
        varnames = set(code.co_varnames[: code.co_argcount])
        has_dispatcher_param = (
            "command_dispatcher" in varnames or "query_dispatcher" in varnames
        )
        if not has_dispatcher_param:
            failures.append(f"{sorted(route.methods)} {route.path} ({route.endpoint.__name__})")

    assert not failures, (
        "Endpoints missing CQRS dispatcher dependency:\n" + "\n".join(failures)
    )


def test_api_modules_do_not_call_services_directly() -> None:
    """API controller modules must not inject domain services."""
    banned_patterns = (
        "get_auth_service",
        "get_category_service",
        "get_clothing_item_service",
        "get_outfit_service",
        "get_calendar_event_service",
        "get_conversation_service",
        "get_adelle_service",
    )
    offenders: list[str] = []
    for root in API_MODULES:
        for path in root.rglob("*.py"):
            if path.name == "__init__.py":
                continue
            text = path.read_text(encoding="utf-8")
            for pattern in banned_patterns:
                if pattern in text:
                    offenders.append(f"{path.relative_to(REPO_ROOT)}: {pattern}")
    assert not offenders, "API modules still call services directly:\n" + "\n".join(
        offenders
    )


def test_command_and_query_registration_covers_domains(db_session) -> None:
    """Full registration should expose handlers for every business domain."""
    from app.ai.cache.wardrobe_version import WardrobeVersionService
    from app.ai.garment_analysis.analyzer import GarmentAnalyzer
    from app.ai.services.conversation_service import ConversationService
    from app.ai.wardrobe_index.cache import WardrobeIndexCache
    from app.ai.wardrobe_index.provider import CachedOutfitWardrobeProvider
    from app.cqrs.commands.auth import LoginUserCommand, RegisterUserCommand
    from app.cqrs.commands.calendar import CreateCalendarEventCommand
    from app.cqrs.commands.category import CreateCategoryCommand
    from app.cqrs.commands.clothing import CreateClothingCommand
    from app.cqrs.commands.conversation import (
        CreateConversationCommand,
        SendMessageCommand,
        StreamMessageCommand,
    )
    from app.cqrs.commands.outfit import CreateOutfitCommand
    from app.cqrs.handlers.analytics_query_handler import (
        GetDashboardAnalyticsQueryHandler,
    )
    from app.cqrs.queries.auth import GetCurrentUserQuery
    from app.cqrs.queries.calendar import GetCalendarEventsQuery
    from app.cqrs.queries.category import GetCategoriesQuery
    from app.cqrs.queries.clothing import GetWardrobeQuery
    from app.cqrs.queries.conversation import ListConversationsQuery
    from app.cqrs.queries.outfit import GetOutfitsQuery
    from app.cqrs.registration import build_command_dispatcher, build_query_dispatcher
    from app.events.projections import ClothingItemProjection, OutfitProjection
    from app.repositories.calendar_entry_repository import CalendarEntryRepository
    from app.repositories.calendar_event_repository import CalendarEventRepository
    from app.repositories.category_repository import CategoryRepository
    from app.repositories.clothing_item_repository import ClothingItemRepository
    from app.repositories.conversation_repository import ConversationRepository
    from app.repositories.event_repository import EventRepository
    from app.repositories.outfit_repository import OutfitRepository
    from app.repositories.user_repository import UserRepository
    from app.services.auth_service import AuthService
    from app.services.calendar_entry_service import CalendarEntryService
    from app.services.calendar_event_service import CalendarEventService
    from app.services.category_service import CategoryService
    from app.services.clothing_item_service import ClothingItemService
    from app.services.event_store_service import EventStoreService
    from app.services.outfit_service import OutfitService

    event_store = EventStoreService(
        EventRepository(db_session),
        clothing_projection=ClothingItemProjection(db_session),
        outfit_projection=OutfitProjection(db_session),
    )
    auth_service = AuthService(UserRepository(db_session), event_store)
    category_service = CategoryService(CategoryRepository(db_session))
    clothing_repo = ClothingItemRepository(db_session)
    outfit_repo = OutfitRepository(db_session)
    clothing_service = ClothingItemService(
        clothing_repo,
        CategoryRepository(db_session),
        garment_analyzer=GarmentAnalyzer(llm_gateway=None),
        event_store=event_store,
    )
    outfit_service = OutfitService(outfit_repo, clothing_repo, event_store=event_store)
    calendar_service = CalendarEventService(
        CalendarEventRepository(db_session),
        outfit_repo,
    )
    conversation_service = ConversationService(
        ConversationRepository(db_session),
        event_store,
    )

    command_dispatcher = build_command_dispatcher(
        auth_service=auth_service,
        category_service=category_service,
        clothing_item_service=clothing_service,
        outfit_service=outfit_service,
        calendar_event_service=calendar_service,
        calendar_entry_service=CalendarEntryService(
            CalendarEntryRepository(db_session),
            outfit_repo,
        ),
        conversation_service=conversation_service,
        adelle_service=MagicMock(),
    )
    wardrobe_provider = CachedOutfitWardrobeProvider(
        clothing_item_repository=clothing_repo,
        wardrobe_version_service=WardrobeVersionService(
            clothing_item_repository=clothing_repo,
            outfit_repository=outfit_repo,
        ),
        wardrobe_index_cache=WardrobeIndexCache(),
    )
    query_dispatcher = build_query_dispatcher(
        auth_service=auth_service,
        category_service=category_service,
        clothing_item_service=clothing_service,
        outfit_service=outfit_service,
        calendar_event_service=calendar_service,
        calendar_entry_service=CalendarEntryService(
            CalendarEntryRepository(db_session),
            outfit_repo,
        ),
        conversation_service=conversation_service,
        get_dashboard_analytics_handler=GetDashboardAnalyticsQueryHandler(
            wardrobe_provider,
            clothing_repo,
            outfit_repo,
        ),
    )

    required_commands = {
        RegisterUserCommand,
        LoginUserCommand,
        CreateCategoryCommand,
        CreateClothingCommand,
        CreateOutfitCommand,
        CreateCalendarEventCommand,
        CreateConversationCommand,
        SendMessageCommand,
        StreamMessageCommand,
    }
    required_queries = {
        GetCurrentUserQuery,
        GetCategoriesQuery,
        GetWardrobeQuery,
        GetOutfitsQuery,
        GetCalendarEventsQuery,
        ListConversationsQuery,
    }
    assert required_commands <= command_dispatcher.registered_commands()
    assert required_queries <= query_dispatcher.registered_queries()


def test_health_endpoint_is_exempt_from_cqrs() -> None:
    """Health checks remain infrastructure and do not use CQRS."""
    health_routes = [
        route
        for route in app.routes
        if isinstance(route, APIRoute) and route.path.endswith("/health")
    ]
    assert health_routes
    for route in health_routes:
        varnames = set(route.endpoint.__code__.co_varnames)
        assert "command_dispatcher" not in varnames
        assert "query_dispatcher" not in varnames
