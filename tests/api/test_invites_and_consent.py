"""Invite signup and first-login terms acceptance."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from starlette.exceptions import HTTPException

from app.api.auth import router
from app.core.dependencies import (
    get_command_dispatcher,
    get_query_dispatcher,
    get_user_repository,
)
from app.core.exception_handlers import (
    app_error_handler,
    http_exception_handler,
    unexpected_error_handler,
    validation_error_handler,
)
from app.core.exceptions import AppError, EmailAlreadyRegisteredError, InvalidInviteError, NotOwnerError
from app.core.security import create_access_token
from app.cqrs.commands.auth import (
    AcceptTermsCommand,
    CreateInviteCommand,
    RegisterWithInviteCommand,
)
from app.cqrs.handlers.auth_command_handler import (
    AcceptTermsCommandHandler,
    CreateInviteCommandHandler,
    RegisterWithInviteCommandHandler,
)
from app.cqrs.registration import build_command_dispatcher
from app.repositories.invite_repository import InviteRepository
from app.schemas.auth import RegisterRequest
from app.services.auth_service import AuthService


def _token(url: str) -> str:
    return parse_qs(urlparse(url).query)["invite"][0]


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def test_invite_and_consent_commands_are_registered() -> None:
    dispatcher = build_command_dispatcher(
        auth_service=SimpleNamespace(),
        category_service=SimpleNamespace(),
        clothing_item_service=SimpleNamespace(),
        outfit_service=SimpleNamespace(),
        calendar_event_service=SimpleNamespace(),
        conversation_service=SimpleNamespace(),
        adelle_service=SimpleNamespace(),
    )
    registered = dispatcher.registered_commands()
    assert CreateInviteCommand in registered
    assert RegisterWithInviteCommand in registered
    assert AcceptTermsCommand in registered


def test_owner_link_signs_up_once_then_terms_are_recorded(primary_user, user_repository, db_session):
    service = AuthService(user_repository, invite_repository=InviteRepository(db_session))
    created = service.create_invite(primary_user.id)
    token = _token(created.invite_url)
    assert created.invite_url.startswith("http://localhost:5173/register?invite=")

    user = service.register_with_invite(
        token,
        RegisterRequest(email="guest@example.com", password="password123", display_name="Guest"),
    )
    assert user.email == "guest@example.com"
    assert user.terms_accepted_at is None

    accepted = service.accept_terms(user)
    assert accepted.terms_accepted_at is not None
    stored = user_repository.get_by_id(user.id)
    assert stored is not None and stored.terms_accepted_at is not None
    again = service.accept_terms(stored)
    assert again.terms_accepted_at is not None
    assert _utc(again.terms_accepted_at) == _utc(accepted.terms_accepted_at)

    with pytest.raises(InvalidInviteError):
        service.register_with_invite(
            token,
            RegisterRequest(email="other@example.com", password="password123", display_name="Other"),
        )


def test_expired_invite_is_rejected_and_a_taken_email_does_not_consume_it(
    primary_user, user_repository, db_session,
):
    invites = InviteRepository(db_session)
    service = AuthService(user_repository, invite_repository=invites)
    invites.create(
        token="expired-token",
        created_by_user_id=primary_user.id,
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
    )
    with pytest.raises(InvalidInviteError):
        service.register_with_invite(
            "expired-token",
            RegisterRequest(email="guest@example.com", password="password123", display_name="Guest"),
        )

    created = service.create_invite(None)
    token = _token(created.invite_url)
    with pytest.raises(EmailAlreadyRegisteredError):
        service.register_with_invite(
            token,
            RegisterRequest(email=primary_user.email, password="password123", display_name="Guest"),
        )
    user = service.register_with_invite(
        token,
        RegisterRequest(email="guest@example.com", password="password123", display_name="Guest"),
    )
    assert user.email == "guest@example.com"


def test_only_the_earliest_account_can_mint_invites(
    primary_user, secondary_user, user_repository, db_session,
):
    primary_user.created_at = datetime.now(timezone.utc) - timedelta(days=1)
    db_session.commit()
    service = AuthService(user_repository, invite_repository=InviteRepository(db_session))
    service.create_invite(primary_user.id)
    with pytest.raises(NotOwnerError):
        service.create_invite(secondary_user.id)


def test_a_second_consume_of_the_same_invite_changes_no_row(
    primary_user, user_repository, db_session,
):
    service = AuthService(user_repository, invite_repository=InviteRepository(db_session))
    created = service.create_invite(primary_user.id)
    token = _token(created.invite_url)
    body = RegisterRequest(email="guest@example.com", password="password123", display_name="Guest")
    service.register_with_invite(token, body)
    with pytest.raises(InvalidInviteError):
        service.register_with_invite(
            token,
            RegisterRequest(email="other@example.com", password="password123", display_name="Other"),
        )


def test_http_invite_signup_and_consent(primary_user, user_repository, db_session):
    service = AuthService(user_repository, invite_repository=InviteRepository(db_session))
    application = FastAPI()
    application.include_router(router, prefix="/api/v1")
    for kind, handler in (
        (AppError, app_error_handler),
        (HTTPException, http_exception_handler),
        (RequestValidationError, validation_error_handler),
        (Exception, unexpected_error_handler),
    ):
        application.add_exception_handler(kind, handler)

    def execute(command):
        if isinstance(command, CreateInviteCommand):
            return CreateInviteCommandHandler(service).handle(command)
        if isinstance(command, RegisterWithInviteCommand):
            return RegisterWithInviteCommandHandler(service).handle(command)
        if isinstance(command, AcceptTermsCommand):
            return AcceptTermsCommandHandler(service).handle(command)
        raise AssertionError(type(command))

    application.dependency_overrides[get_command_dispatcher] = lambda: SimpleNamespace(execute=execute)
    application.dependency_overrides[get_query_dispatcher] = lambda: SimpleNamespace(
        execute=lambda query: service.get_current_user_profile(query.user),
    )
    application.dependency_overrides[get_user_repository] = lambda: user_repository

    with TestClient(application) as client:
        assert client.post("/api/v1/auth/invites").status_code == 401

        owner = {"Authorization": f"Bearer {create_access_token(primary_user.id)}"}
        created = client.post("/api/v1/auth/invites", headers=owner)
        assert created.status_code == 201
        token = _token(created.json()["invite_url"])
        assert token not in created.json()["invite_url"].split("invite=")[0]

        rejected = client.post(
            "/api/v1/auth/invites/missing-token/register",
            json={"email": "guest@example.com", "password": "password123", "display_name": "Guest"},
        )
        assert rejected.status_code == 400
        assert rejected.json()["error"]["code"] == "INVALID_INVITE"
        assert "missing-token" not in rejected.text

        registered = client.post(
            f"/api/v1/auth/invites/{token}/register",
            json={"email": "guest@example.com", "password": "password123", "display_name": "Guest"},
        )
        assert registered.status_code == 201
        assert registered.json()["terms_accepted_at"] is None

        guest = user_repository.get_by_email("guest@example.com")
        assert guest is not None
        headers = {"Authorization": f"Bearer {create_access_token(guest.id)}"}
        profile = client.get("/api/v1/auth/me", headers=headers)
        assert profile.status_code == 200
        assert profile.json()["terms_accepted_at"] is None

        consent = client.post("/api/v1/auth/me/consent", headers=headers)
        assert consent.status_code == 200
        assert consent.json()["terms_accepted_at"]
        repeat = client.post("/api/v1/auth/me/consent", headers=headers)
        assert repeat.json()["terms_accepted_at"] == consent.json()["terms_accepted_at"]
