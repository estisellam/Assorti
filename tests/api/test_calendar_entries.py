"""Day-level outfit assignments on the calendar."""

from types import SimpleNamespace
from uuid import uuid4

from app.api.calendar_entries import router
from app.core.dependencies import (
    get_command_dispatcher,
    get_current_user,
    get_query_dispatcher,
)
from app.core.exception_handlers import (
    app_error_handler,
    http_exception_handler,
    unexpected_error_handler,
    validation_error_handler,
)
from app.core.exceptions import AppError
from app.cqrs.registration import build_command_dispatcher, build_query_dispatcher
from app.models.outfit import Outfit
from app.repositories.calendar_entry_repository import CalendarEntryRepository
from app.repositories.outfit_repository import OutfitRepository
from app.services.calendar_entry_service import CalendarEntryService
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from starlette.exceptions import HTTPException


def _client(db_session, user):
    outfit_repository = OutfitRepository(db_session)
    service = CalendarEntryService(CalendarEntryRepository(db_session), outfit_repository)
    shared = dict(
        auth_service=SimpleNamespace(),
        category_service=SimpleNamespace(),
        clothing_item_service=SimpleNamespace(),
        outfit_service=SimpleNamespace(),
        calendar_event_service=SimpleNamespace(),
        calendar_entry_service=service,
        conversation_service=SimpleNamespace(),
    )
    application = FastAPI()
    application.include_router(router, prefix="/api/v1")
    for kind, handler in (
        (AppError, app_error_handler),
        (HTTPException, http_exception_handler),
        (RequestValidationError, validation_error_handler),
        (Exception, unexpected_error_handler),
    ):
        application.add_exception_handler(kind, handler)
    application.dependency_overrides[get_current_user] = lambda: user
    application.dependency_overrides[get_command_dispatcher] = lambda: build_command_dispatcher(
        **shared,
        adelle_service=SimpleNamespace(),
    )
    application.dependency_overrides[get_query_dispatcher] = lambda: build_query_dispatcher(
        **shared,
        get_dashboard_analytics_handler=SimpleNamespace(handle=lambda _query: None),
    )
    return TestClient(application)


def test_assign_lists_only_that_month_and_rejects_another_users_outfit(
    db_session,
    primary_user,
    secondary_user,
):
    owned = Outfit(
        id=uuid4(),
        user_id=primary_user.id,
        name="Linen day",
        image_path="/uploads/linen.jpg",
    )
    replacement = Outfit(id=uuid4(), user_id=primary_user.id, name="Evening suit")
    foreign = Outfit(id=uuid4(), user_id=secondary_user.id, name="Not mine")
    db_session.add_all([owned, replacement, foreign])
    db_session.commit()

    client = _client(db_session, primary_user)
    created = client.put(
        "/api/v1/calendar-entries/2026-12-04",
        json={"outfit_id": str(owned.id)},
    )
    assert created.status_code == 200
    body = created.json()
    assert body["date"] == "2026-12-04"
    assert body["outfit_name"] == "Linen day"
    assert body["thumbnail_path"] == "/uploads/linen.jpg"

    listed = client.get("/api/v1/calendar-entries", params={"year": 2026, "month": 12})
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    other_month = client.get("/api/v1/calendar-entries", params={"year": 2026, "month": 11})
    assert other_month.json()["items"] == []

    stolen = client.put(
        "/api/v1/calendar-entries/2026-12-04",
        json={"outfit_id": str(foreign.id)},
    )
    assert stolen.status_code == 404

    replaced = client.put(
        "/api/v1/calendar-entries/2026-12-04",
        json={"outfit_id": str(replacement.id)},
    )
    assert replaced.status_code == 200
    assert replaced.json()["outfit_name"] == "Evening suit"
    assert client.get("/api/v1/calendar-entries", params={"year": 2026, "month": 12}).json()["total"] == 1

    missing = client.delete("/api/v1/calendar-entries/2026-12-05")
    assert missing.status_code == 404
    cleared = client.delete("/api/v1/calendar-entries/2026-12-04")
    assert cleared.status_code == 204
    assert client.get("/api/v1/calendar-entries", params={"year": 2026, "month": 12}).json()["items"] == []
