"""Registration validation contracts; no database calls or live accounts."""
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from app.api.auth import router
from app.core.dependencies import get_command_dispatcher
from app.core.exception_handlers import validation_error_handler
from fastapi.exceptions import RequestValidationError


@pytest.fixture
def registration_client():
    application = FastAPI()
    application.include_router(router, prefix='/api/v1')
    application.add_exception_handler(RequestValidationError, validation_error_handler)
    calls = []

    def execute(command):
        calls.append(command)
        return SimpleNamespace(id=uuid4(), email=command.payload.email,
            display_name=command.payload.display_name, avatar_url=None,
            style_preferences=None, created_at=datetime.now(timezone.utc), updated_at=None)

    application.dependency_overrides[get_command_dispatcher] = lambda: SimpleNamespace(execute=execute)
    with TestClient(application) as client:
        yield client, calls


@pytest.mark.parametrize('updates,field,category', [
    ({'password': 'short'}, 'password', 'string_too_short'),
    ({'password': 'א' * 37}, 'password', 'value_error'),
    ({'password': 'x' * 129}, 'password', 'string_too_long'),
    ({'display_name': ''}, 'display_name', 'string_too_short'),
    ({'display_name': 'x' * 256}, 'display_name', 'string_too_long'),
    ({'email': 'synthetic@example.test'}, 'email', 'value_error'),
    ({'email': 'not-an-email'}, 'email', 'value_error'),
    ({'password': {'private-marker': 'never-echo'}}, 'password', 'string_type'),
])
def test_registration_returns_content_free_field_errors(registration_client, updates, field, category):
    client, calls = registration_client
    response = client.post('/api/v1/auth/register', json={
        'email': 'synthetic@example.com', 'password': 'synthetic-password',
        'display_name': 'Synthetic', **updates,
    })
    assert response.status_code == 422
    assert response.json()['error']['details']['errors'] == [
        {'loc': ['body', field], 'type': category},
    ]
    assert 'never-echo' not in response.text and 'synthetic-password' not in response.text
    assert calls == []


def test_mobile_registration_field_names_are_accepted(registration_client):
    client, calls = registration_client
    response = client.post('/api/v1/auth/register', json={
        'email': 'synthetic@example.com', 'password': 'א' * 36,
        'display_name': 'Synthetic',
    })
    assert response.status_code == 201
    assert len(calls) == 1
    assert set(calls[0].payload.model_dump()) == {'email', 'password', 'display_name'}
