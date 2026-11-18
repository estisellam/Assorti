"""Tests for real Event Sourcing: store, aggregates, concurrency, projections."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from app.events.clothing_aggregate import ClothingItemAggregate
from app.events.exceptions import ConcurrencyConflictError
from app.events.outfit_aggregate import OutfitAggregate
from app.events.projections import ClothingItemProjection, OutfitProjection
from app.events.replay import ProjectionReplayService
from app.events.types import AggregateType, EventType
from app.models.category import Category
from app.models.clothing_item import ClothingItem
from app.models.outfit import Outfit
from app.models.user import User
from app.repositories.category_repository import CategoryRepository
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.event_repository import EventRepository
from app.repositories.outfit_repository import OutfitRepository
from app.schemas.clothing_item import ClothingItemCreate, ClothingItemUpdate
from app.schemas.outfit import OutfitCreate, OutfitUpdate
from app.services.clothing_item_service import ClothingItemService
from app.services.event_store_service import EventStoreService
from app.services.outfit_service import OutfitService


@pytest.fixture()
def category(db_session: Session) -> Category:
    category = Category(
        id=uuid4(),
        name="Tops",
        slug="tops",
        sort_order=1,
        is_system=True,
    )
    db_session.add(category)
    db_session.commit()
    return category


@pytest.fixture()
def event_repository(db_session: Session) -> EventRepository:
    return EventRepository(db_session)


@pytest.fixture()
def event_store(db_session: Session, event_repository: EventRepository) -> EventStoreService:
    return EventStoreService(
        event_repository,
        clothing_projection=ClothingItemProjection(db_session),
        outfit_projection=OutfitProjection(db_session),
    )


@pytest.fixture()
def clothing_service(
    db_session: Session,
    event_store: EventStoreService,
) -> ClothingItemService:
    return ClothingItemService(
        ClothingItemRepository(db_session),
        CategoryRepository(db_session),
        event_store=event_store,
    )


@pytest.fixture()
def outfit_service(
    db_session: Session,
    event_store: EventStoreService,
) -> OutfitService:
    return OutfitService(
        OutfitRepository(db_session),
        ClothingItemRepository(db_session),
        event_store=event_store,
    )


@pytest.fixture()
def replay_service(
    db_session: Session,
    event_store: EventStoreService,
    event_repository: EventRepository,
) -> ProjectionReplayService:
    return ProjectionReplayService(
        session=db_session,
        event_store=event_store,
        event_repository=event_repository,
        clothing_projection=ClothingItemProjection(db_session),
        outfit_projection=OutfitProjection(db_session),
    )


class TestEventAppend:
    def test_append_assigns_sequential_versions(
        self,
        event_store: EventStoreService,
        primary_user: User,
    ) -> None:
        aggregate_id = uuid4()
        first = event_store.append(
            aggregate_type=AggregateType.CLOTHING_ITEM,
            aggregate_id=aggregate_id,
            event_type=EventType.CLOTHING_CREATED,
            user_id=primary_user.id,
            payload={"id": str(aggregate_id), "name": "Blouse"},
        )
        second = event_store.append(
            aggregate_type=AggregateType.CLOTHING_ITEM,
            aggregate_id=aggregate_id,
            event_type=EventType.CLOTHING_UPDATED,
            user_id=primary_user.id,
            payload={"id": str(aggregate_id), "name": "Silk Blouse"},
        )
        assert first is not None and second is not None
        assert first.version == 1
        assert second.version == 2
        assert first.event_metadata == {}
        events = event_store.list_for_aggregate(
            aggregate_type=AggregateType.CLOTHING_ITEM,
            aggregate_id=aggregate_id,
        )
        assert [event.version for event in events] == [1, 2]


class TestAggregateReplay:
    def test_clothing_aggregate_replays_to_current_state(self) -> None:
        aggregate = ClothingItemAggregate.create(
            user_id=uuid4(),
            data={
                "name": "Blouse",
                "category_id": uuid4(),
                "color": "white",
                "is_favorite": False,
            },
        )
        aggregate.update({"color": "ivory", "is_favorite": True})
        pending = list(aggregate.pending_events)
        rebuilt = ClothingItemAggregate(aggregate_id=aggregate.aggregate_id)
        rebuilt.load_from_history(pending)
        assert rebuilt.name == "Blouse"
        assert rebuilt.color == "ivory"
        assert rebuilt.is_favorite is True
        assert rebuilt.version == 3
        assert rebuilt.deleted is False

    def test_outfit_aggregate_replays_items(self) -> None:
        user_id = uuid4()
        item_a = uuid4()
        item_b = uuid4()
        aggregate = OutfitAggregate.create(
            user_id=user_id,
            data={"name": "Office Look", "season": "autumn"},
        )
        aggregate.add_item(item_a)
        aggregate.add_item(item_b)
        aggregate.remove_item(item_a)
        pending = list(aggregate.pending_events)
        rebuilt = OutfitAggregate(aggregate_id=aggregate.aggregate_id)
        rebuilt.load_from_history(pending)
        assert rebuilt.name == "Office Look"
        assert rebuilt.clothing_item_ids == [item_b]
        assert rebuilt.version == 4


class TestVersionConflicts:
    def test_stale_expected_version_is_rejected(
        self,
        event_store: EventStoreService,
        primary_user: User,
        category: Category,
    ) -> None:
        aggregate = ClothingItemAggregate.create(
            user_id=primary_user.id,
            data={
                "name": "Blouse",
                "category_id": category.id,
                "color": "navy",
            },
        )
        event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.CLOTHING_ITEM,
            user_id=primary_user.id,
        )
        stale = event_store.load_clothing_aggregate(aggregate.aggregate_id)
        stale.version = 0
        stale.update({"color": "black"})
        with pytest.raises(ConcurrencyConflictError) as exc_info:
            event_store.save_aggregate(
                stale,
                aggregate_type=AggregateType.CLOTHING_ITEM,
                user_id=primary_user.id,
            )
        assert exc_info.value.details["actual_version"] == 1


class TestProjectionAndReplay:
    def test_clothing_create_projects_read_model(
        self,
        clothing_service: ClothingItemService,
        primary_user: User,
        category: Category,
        db_session: Session,
        event_store: EventStoreService,
    ) -> None:
        response = clothing_service.create_item(
            primary_user,
            ClothingItemCreate(
                name="White Blouse",
                category_id=category.id,
                color="white",
            ),
        )
        row = db_session.get(ClothingItem, response.id)
        assert row is not None
        assert row.name == "White Blouse"
        events = event_store.list_for_aggregate(
            aggregate_type=AggregateType.CLOTHING_ITEM,
            aggregate_id=response.id,
        )
        assert len(events) == 1
        assert events[0].event_type == EventType.CLOTHING_CREATED
        assert events[0].version == 1

    def test_clothing_update_and_favorite_append_events(
        self,
        clothing_service: ClothingItemService,
        primary_user: User,
        category: Category,
        event_store: EventStoreService,
    ) -> None:
        created = clothing_service.create_item(
            primary_user,
            ClothingItemCreate(name="Trousers", category_id=category.id, color="black"),
        )
        clothing_service.update_item(
            primary_user,
            created.id,
            ClothingItemUpdate(is_favorite=True, color="charcoal"),
        )
        events = event_store.list_for_aggregate(
            aggregate_type=AggregateType.CLOTHING_ITEM,
            aggregate_id=created.id,
        )
        assert [event.event_type for event in events] == [
            EventType.CLOTHING_CREATED,
            EventType.CLOTHING_UPDATED,
            EventType.CLOTHING_FAVORITED,
        ]
        reloaded = event_store.load_clothing_aggregate(created.id)
        assert reloaded.color == "charcoal"
        assert reloaded.is_favorite is True

    def test_outfit_items_are_event_sourced(
        self,
        clothing_service: ClothingItemService,
        outfit_service: OutfitService,
        primary_user: User,
        category: Category,
        event_store: EventStoreService,
    ) -> None:
        item = clothing_service.create_item(
            primary_user,
            ClothingItemCreate(name="Blazer", category_id=category.id),
        )
        outfit = outfit_service.create_outfit(
            primary_user,
            OutfitCreate(name="Work Look", occasion="work"),
        )
        outfit_service.add_outfit_item(primary_user, outfit.id, item.id)
        events = event_store.list_for_aggregate(
            aggregate_type=AggregateType.OUTFIT,
            aggregate_id=outfit.id,
        )
        assert EventType.OUTFIT_CREATED in {event.event_type for event in events}
        assert EventType.OUTFIT_ITEM_ADDED in {event.event_type for event in events}
        rebuilt = event_store.load_outfit_aggregate(outfit.id)
        assert rebuilt.clothing_item_ids == [item.id]

    def test_replay_rebuilds_projections_from_event_store(
        self,
        clothing_service: ClothingItemService,
        outfit_service: OutfitService,
        primary_user: User,
        category: Category,
        db_session: Session,
        replay_service: ProjectionReplayService,
        event_store: EventStoreService,
    ) -> None:
        item = clothing_service.create_item(
            primary_user,
            ClothingItemCreate(name="Coat", category_id=category.id, color="camel"),
        )
        outfit = outfit_service.create_outfit(
            primary_user,
            OutfitCreate(name="Winter Look"),
        )
        outfit_service.add_outfit_item(primary_user, outfit.id, item.id)
        clothing_service.update_item(
            primary_user,
            item.id,
            ClothingItemUpdate(name="Camel Coat"),
        )

        # Corrupt read models, then rebuild from the event store.
        row = db_session.get(ClothingItem, item.id)
        assert row is not None
        row.name = "CORRUPTED"
        outfit_row = db_session.get(Outfit, outfit.id)
        assert outfit_row is not None
        outfit_row.name = "CORRUPTED"
        db_session.commit()

        counts = replay_service.replay_all(clear_read_models=True)
        assert counts["clothing_items"] >= 1
        assert counts["outfits"] >= 1

        restored_item = db_session.get(ClothingItem, item.id)
        restored_outfit = db_session.get(Outfit, outfit.id)
        assert restored_item is not None
        assert restored_outfit is not None
        assert restored_item.name == "Camel Coat"
        assert restored_outfit.name == "Winter Look"

        aggregate = event_store.load_clothing_aggregate(item.id)
        assert aggregate.name == "Camel Coat"
        assert aggregate.deleted is False

    def test_delete_removes_projection_but_keeps_events(
        self,
        clothing_service: ClothingItemService,
        primary_user: User,
        category: Category,
        db_session: Session,
        event_store: EventStoreService,
    ) -> None:
        created = clothing_service.create_item(
            primary_user,
            ClothingItemCreate(name="Scarves", category_id=category.id),
        )
        clothing_service.delete_item(primary_user, created.id)
        assert db_session.get(ClothingItem, created.id) is None
        events = event_store.list_for_aggregate(
            aggregate_type=AggregateType.CLOTHING_ITEM,
            aggregate_id=created.id,
        )
        assert events[-1].event_type == EventType.CLOTHING_DELETED
        aggregate = event_store.load_clothing_aggregate(created.id)
        assert aggregate.deleted is True

    def test_delete_clears_stale_projection_when_already_deleted(
        self,
        clothing_service: ClothingItemService,
        primary_user: User,
        category: Category,
        db_session: Session,
        event_store: EventStoreService,
    ) -> None:
        created = clothing_service.create_item(
            primary_user,
            ClothingItemCreate(name="Ghost Shoe", category_id=category.id),
        )
        clothing_service.delete_item(primary_user, created.id)
        db_session.add(
            ClothingItem(
                id=created.id,
                user_id=primary_user.id,
                category_id=category.id,
                name="Ghost Shoe",
            )
        )
        db_session.commit()
        clothing_service.delete_item(primary_user, created.id)
        assert db_session.get(ClothingItem, created.id) is None
        events = event_store.list_for_aggregate(
            aggregate_type=AggregateType.CLOTHING_ITEM,
            aggregate_id=created.id,
        )
        assert events[-1].event_type == EventType.CLOTHING_DELETED
