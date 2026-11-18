"""Calendar event service tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.core.exceptions import CalendarEventNotFoundError, OutfitNotFoundError
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.repositories.outfit_repository import OutfitRepository
from app.repositories.user_repository import UserRepository
from app.schemas.calendar_event import CalendarEventCreate, CalendarEventUpdate
from app.services.calendar_event_service import CalendarEventService


@pytest.fixture()
def calendar_services(db_session) -> CalendarEventService:
    return CalendarEventService(
        CalendarEventRepository(db_session),
        OutfitRepository(db_session),
    )


def test_create_and_list_upcoming_events(
    calendar_services: CalendarEventService,
    primary_user,
) -> None:
    starts_at = datetime.now(timezone.utc) + timedelta(days=2)
    created = calendar_services.create_event(
        primary_user,
        CalendarEventCreate(
            title="Client dinner",
            starts_at=starts_at,
            occasion="Work",
            location="Midtown",
            dress_code="Business",
        ),
    )

    listed = calendar_services.list_events(primary_user, upcoming_only=True)
    assert listed.total == 1
    assert listed.items[0].id == created.id
    assert listed.items[0].title == "Client dinner"
    assert listed.items[0].linked_outfit_name is None
    assert listed.items[0].date_label
    assert any(
        month in listed.items[0].date_label
        for month in ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    )


def test_all_day_event_today_remains_discoverable_in_upcoming(
    calendar_services: CalendarEventService,
    primary_user,
) -> None:
    now = datetime.now(timezone.utc)
    created = calendar_services.create_event(
        primary_user,
        CalendarEventCreate(
            title="Gallery opening",
            starts_at=now.replace(hour=0, minute=0, second=0, microsecond=0),
            all_day=True,
            occasion="Evening",
            dress_code="Cocktail",
        ),
    )

    listed = calendar_services.list_events(primary_user, upcoming_only=True)
    assert created.id in {event.id for event in listed.items}


def test_link_outfit_to_event(
    calendar_services: CalendarEventService,
    primary_user,
    db_session,
) -> None:
    outfit_repo = OutfitRepository(db_session)
    outfit = outfit_repo.create(
        primary_user.id,
        {"name": "Boardroom look", "is_favorite": False},
    )
    created = calendar_services.create_event(
        primary_user,
        CalendarEventCreate(
            title="Board meeting",
            starts_at=datetime.now(timezone.utc) + timedelta(days=1),
            occasion="Work",
        ),
    )

    updated = calendar_services.update_event(
        primary_user,
        created.id,
        CalendarEventUpdate(outfit_id=outfit.id),
    )
    assert updated.outfit_id == outfit.id
    assert updated.linked_outfit_name == "Boardroom look"


def test_rejects_foreign_outfit_link(
    calendar_services: CalendarEventService,
    primary_user,
    db_session,
) -> None:
    other_user = UserRepository(db_session).create(
        email=f"other-{uuid4()}@example.com",
        password_hash="hash",
        display_name="Other User",
    )
    foreign_outfit = OutfitRepository(db_session).create(
        other_user.id,
        {"name": "Private look", "is_favorite": False},
    )

    with pytest.raises(OutfitNotFoundError):
        calendar_services.create_event(
            primary_user,
            CalendarEventCreate(
                title="Gala",
                starts_at=datetime.now(timezone.utc) + timedelta(days=3),
                occasion="Formal",
                outfit_id=foreign_outfit.id,
            ),
        )


def test_get_missing_event_raises(
    calendar_services: CalendarEventService,
    primary_user,
) -> None:
    with pytest.raises(CalendarEventNotFoundError):
        calendar_services.get_event(primary_user, uuid4())


def test_get_events_for_date_range_returns_day_events(
    calendar_services: CalendarEventService,
    primary_user,
) -> None:
    target = datetime.now(timezone.utc) + timedelta(days=4)
    calendar_services.create_event(
        primary_user,
        CalendarEventCreate(
            title="Morning run",
            starts_at=target.replace(hour=8, minute=0),
            occasion="Fitness",
        ),
    )
    calendar_services.create_event(
        primary_user,
        CalendarEventCreate(
            title="Team lunch",
            starts_at=target.replace(hour=12, minute=30),
            occasion="Work",
        ),
    )
    events = calendar_services.get_events_for_date_range(primary_user, target.date())
    assert len(events) == 2
    titles = {event.title for event in events}
    assert titles == {"Morning run", "Team lunch"}
