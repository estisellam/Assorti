"""Tests for the append-only event store."""

import pytest
from sqlalchemy.orm import Session

from app.events.types import EventType
from app.repositories.event_repository import EventRepository
from app.services.event_store_service import EventStoreService
from app.models.user import User


@pytest.fixture()
def event_store(db_session: Session) -> EventStoreService:
    return EventStoreService(EventRepository(db_session))


class TestEventStoreService:
    def test_append_persists_immutable_event(
        self,
        event_store: EventStoreService,
        primary_user: User,
    ) -> None:
        event = event_store.append(
            aggregate_type="User",
            aggregate_id=primary_user.id,
            event_type=EventType.USER_LOGGED_IN,
            user_id=primary_user.id,
            payload={"email": primary_user.email},
        )
        assert event is not None
        assert event.event_type == EventType.USER_LOGGED_IN
        assert event.version == 1
        assert event.payload["email"] == primary_user.email

    def test_list_for_user_returns_recent_events(
        self,
        event_store: EventStoreService,
        primary_user: User,
    ) -> None:
        event_store.append(
            aggregate_type="User",
            aggregate_id=primary_user.id,
            event_type=EventType.USER_REGISTERED,
            user_id=primary_user.id,
            payload={"email": primary_user.email},
        )
        events = event_store.list_for_user(primary_user.id)
        assert len(events) == 1
        assert events[0].event_type == EventType.USER_REGISTERED

    def test_list_for_aggregate_returns_chronological_events(
        self,
        event_store: EventStoreService,
        primary_user: User,
    ) -> None:
        event_store.append(
            aggregate_type="Conversation",
            aggregate_id=primary_user.id,
            event_type=EventType.CONVERSATION_STARTED,
            user_id=primary_user.id,
            payload={"title": "First look"},
        )
        events = event_store.list_for_aggregate(
            aggregate_type="Conversation",
            aggregate_id=primary_user.id,
        )
        assert len(events) == 1
        assert events[0].payload["title"] == "First look"
