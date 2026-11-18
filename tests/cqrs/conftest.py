"""Shared fixtures for CQRS dispatcher tests."""

from uuid import uuid4

import pytest
from app.ai.garment_analysis.analyzer import GarmentAnalyzer
from app.events.projections import ClothingItemProjection, OutfitProjection
from app.models.category import Category
from app.repositories.category_repository import CategoryRepository
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.event_repository import EventRepository
from app.repositories.outfit_repository import OutfitRepository
from app.services.clothing_item_service import ClothingItemService
from app.services.event_store_service import EventStoreService
from app.services.outfit_service import OutfitService


@pytest.fixture()
def category_repository(db_session) -> CategoryRepository:
    """Provide a category repository bound to the test session."""
    return CategoryRepository(db_session)


@pytest.fixture()
def clothing_item_repository(db_session) -> ClothingItemRepository:
    """Provide a clothing item repository bound to the test session."""
    return ClothingItemRepository(db_session)


@pytest.fixture()
def outfit_repository(db_session) -> OutfitRepository:
    """Provide an outfit repository bound to the test session."""
    return OutfitRepository(db_session)


@pytest.fixture()
def event_store(db_session) -> EventStoreService:
    """Provide an event store with clothing/outfit projections."""
    return EventStoreService(
        EventRepository(db_session),
        clothing_projection=ClothingItemProjection(db_session),
        outfit_projection=OutfitProjection(db_session),
    )


@pytest.fixture()
def category(db_session) -> Category:
    """Create a system category for clothing item tests."""
    category = Category(id=uuid4(), name="Tops", slug="tops-test", is_system=True)
    db_session.add(category)
    db_session.commit()
    return category


@pytest.fixture()
def clothing_item_service(
    clothing_item_repository: ClothingItemRepository,
    category_repository: CategoryRepository,
    event_store: EventStoreService,
) -> ClothingItemService:
    """Provide a clothing item service for CQRS tests."""
    return ClothingItemService(
        clothing_item_repository,
        category_repository,
        garment_analyzer=GarmentAnalyzer(llm_gateway=None),
        event_store=event_store,
    )


@pytest.fixture()
def outfit_service(
    outfit_repository: OutfitRepository,
    clothing_item_repository: ClothingItemRepository,
    event_store: EventStoreService,
) -> OutfitService:
    """Provide an outfit service for CQRS tests."""
    return OutfitService(
        outfit_repository,
        clothing_item_repository,
        event_store=event_store,
    )
