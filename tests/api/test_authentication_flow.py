"""Real auth service/router regressions against fixture-owned SQLite only."""
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
import pytest
from starlette.exceptions import HTTPException

from app.api.auth import router
from app.core.dependencies import get_command_dispatcher, get_query_dispatcher, get_user_repository
from app.core.exception_handlers import app_error_handler, http_exception_handler, validation_error_handler, unexpected_error_handler
from app.core.exceptions import AppError
from app.core.security import create_access_token
from app.cqrs.commands.auth import (
    ChangePasswordCommand,
    RegisterUserCommand,
    LoginUserCommand,
    UpdateProfileCommand,
    UpdateStylePreferencesCommand,
)
from app.services.auth_service import AuthService


@pytest.fixture
def auth_client(user_repository):
    service = AuthService(user_repository)
    app = FastAPI()
    app.include_router(router, prefix='/api/v1')
    for kind, handler in ((AppError, app_error_handler), (HTTPException, http_exception_handler),
                          (RequestValidationError, validation_error_handler), (Exception, unexpected_error_handler)):
        app.add_exception_handler(kind, handler)

    def execute(command):
        if isinstance(command, RegisterUserCommand):
            return service.register(command.payload)
        if isinstance(command, LoginUserCommand):
            return service.login(command.payload)
        if isinstance(command, UpdateProfileCommand):
            return service.update_profile(command.user, command.payload)
        if isinstance(command, UpdateStylePreferencesCommand):
            return service.update_style_preferences(command.user, command.payload)
        assert isinstance(command, ChangePasswordCommand)
        return service.change_password(command.user, command.payload)

    app.dependency_overrides[get_command_dispatcher] = lambda: SimpleNamespace(execute=execute)
    app.dependency_overrides[get_query_dispatcher] = lambda: SimpleNamespace(execute=lambda query: service.get_current_user_profile(query.user))
    app.dependency_overrides[get_user_repository] = lambda: user_repository
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, app, user_repository


def register(client):
    response = client.post('/api/v1/auth/register', json={
        'email': 'synthetic@example.com', 'password': ' synthetic-password ', 'display_name': 'Synthetic',
    })
    assert response.status_code == 201
    return response.json()


def test_registration_login_and_profile_use_real_password_and_token(auth_client):
    client, _, _ = auth_client
    account = register(client)
    login = client.post('/api/v1/auth/login', json={'email': 'SYNTHETIC@example.com', 'password': ' synthetic-password '},
                        headers={'Authorization': 'Bearer stale-token'})
    assert login.status_code == 200
    result = login.json()
    assert result['token_type'] == 'bearer' and result['expires_in'] > 0
    profile = client.get('/api/v1/auth/me', headers={'Authorization': f"Bearer {result['access_token']}"})
    assert profile.status_code == 200 and profile.json()['id'] == account['id']
    assert 'password' not in profile.text


def test_wrong_password_and_unknown_email_have_identical_safe_errors(auth_client):
    client, _, _ = auth_client
    register(client)
    responses = [client.post('/api/v1/auth/login', json={'email': email, 'password': 'wrong-password'})
                 for email in ('synthetic@example.com', 'unknown@example.com')]
    assert [response.status_code for response in responses] == [401, 401]
    assert responses[0].json() == responses[1].json()
    assert responses[0].json()['error']['code'] == 'INVALID_CREDENTIALS'
    assert 'wrong-password' not in responses[0].text and 'unknown@' not in responses[1].text


@pytest.mark.parametrize('payload,expected', [
    ({}, {'email': 'missing', 'password': 'missing'}),
    ({'email': '', 'password': ''}, {'email': 'value_error', 'password': 'string_too_short'}),
    ({'email': 'not-an-email', 'password': 'private-marker'}, {'email': 'value_error'}),
    ({'email': 'synthetic@example.test', 'password': 'private-marker'}, {'email': 'value_error'}),
    ({'email': 'synthetic@example.com'}, {'password': 'missing'}),
    ({'email': 'synthetic@example.com', 'password': 'א' * 37}, {'password': 'value_error'}),
])
def test_login_schema_errors_are_specific_and_content_free(auth_client, payload, expected):
    client, _, _ = auth_client
    response = client.post('/api/v1/auth/login', json=payload)
    assert response.status_code == 422
    error = response.json()['error']
    assert error['code'] == 'VALIDATION_ERROR'
    assert {item['loc'][-1]: item['type'] for item in error['details']['errors']} == expected
    assert 'private-marker' not in response.text and 'synthetic@' not in response.text
    assert all(set(item) == {'loc', 'type'} for item in error['details']['errors'])


@pytest.mark.parametrize('kind', ['missing', 'malformed', 'expired', 'missing_account'])
def test_profile_rejects_invalid_sessions_without_sensitive_details(auth_client, kind):
    client, _, _ = auth_client
    if kind == 'missing':
        headers = {}
    else:
        token = 'not-a-jwt' if kind == 'malformed' else create_access_token(uuid4(), expires_delta=timedelta(seconds=-10) if kind == 'expired' else timedelta(minutes=1))
        headers = {'Authorization': f'Bearer {token}'}
    response = client.get('/api/v1/auth/me', headers=headers)
    assert response.status_code == 401
    assert response.json()['error']['code'] == 'INVALID_TOKEN'
    assert 'not-a-jwt' not in response.text


def test_unhandled_auth_failure_returns_safe_machine_readable_500(auth_client):
    client, app, _ = auth_client
    def broken():
        raise RuntimeError('private database credentials marker')
    app.dependency_overrides[get_command_dispatcher] = broken
    response = client.post('/api/v1/auth/login', json={'email': 'synthetic@example.com', 'password': 'private-marker'})
    assert response.status_code == 500
    assert response.json()['error']['code'] == 'INTERNAL_SERVER_ERROR'
    assert 'private' not in response.text and 'Traceback' not in response.text


def _auth_headers(account):
    return {'Authorization': f"Bearer {account['access_token']}"}


def _register_and_login(client):
    account = register(client)
    login = client.post('/api/v1/auth/login', json={'email': 'synthetic@example.com', 'password': ' synthetic-password '})
    assert login.status_code == 200
    return {**account, 'access_token': login.json()['access_token']}


def test_update_profile_persists_and_is_readable_on_next_login(auth_client):
    client, _, _ = auth_client
    account = _register_and_login(client)
    headers = _auth_headers(account)

    response = client.put('/api/v1/auth/me', json={
        'email': 'synthetic@example.com', 'first_name': 'Ada', 'last_name': 'Lovelace',
        'phone': '555-0100', 'birth_date': '1990-01-01', 'gender': '', 'address': '',
        'city': 'Lyon', 'postal_code': '', 'bio': 'Loves structured blazers.',
    }, headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body['display_name'] == 'Ada Lovelace'
    assert body['style_preferences']['profile']['city'] == 'Lyon'
    assert body['style_preferences']['profile']['bio'] == 'Loves structured blazers.'

    profile = client.get('/api/v1/auth/me', headers=headers)
    assert profile.json()['style_preferences']['profile']['bio'] == 'Loves structured blazers.'


def test_update_profile_rejects_email_already_used_by_another_account(auth_client):
    client, _, _ = auth_client
    _register_and_login(client)
    other = client.post('/api/v1/auth/register', json={
        'email': 'other@example.com', 'password': 'other-password', 'display_name': 'Other',
    })
    assert other.status_code == 201
    other_login = client.post('/api/v1/auth/login', json={'email': 'other@example.com', 'password': 'other-password'})
    headers = {'Authorization': f"Bearer {other_login.json()['access_token']}"}

    response = client.put('/api/v1/auth/me', json={
        'email': 'synthetic@example.com', 'first_name': 'Other', 'last_name': '', 'phone': '',
        'birth_date': '', 'gender': '', 'address': '', 'city': '', 'postal_code': '', 'bio': '',
    }, headers=headers)

    assert response.status_code == 409
    assert response.json()['error']['code'] == 'EMAIL_ALREADY_REGISTERED'


def test_change_password_succeeds_and_old_password_stops_working(auth_client):
    client, _, _ = auth_client
    account = _register_and_login(client)
    headers = _auth_headers(account)

    response = client.put('/api/v1/auth/me/password', json={
        'current_password': ' synthetic-password ', 'new_password': 'new-synthetic-password',
    }, headers=headers)
    assert response.status_code == 204

    old_login = client.post('/api/v1/auth/login', json={'email': 'synthetic@example.com', 'password': ' synthetic-password '})
    assert old_login.status_code == 401
    new_login = client.post('/api/v1/auth/login', json={'email': 'synthetic@example.com', 'password': 'new-synthetic-password'})
    assert new_login.status_code == 200


def test_change_password_rejects_wrong_current_password(auth_client):
    client, _, _ = auth_client
    account = _register_and_login(client)
    headers = _auth_headers(account)

    response = client.put('/api/v1/auth/me/password', json={
        'current_password': 'not-the-real-password', 'new_password': 'new-synthetic-password',
    }, headers=headers)

    assert response.status_code == 401
    assert response.json()['error']['code'] == 'INCORRECT_PASSWORD'


def test_style_preferences_persist_without_clobbering_profile_fields(auth_client):
    client, _, _ = auth_client
    account = _register_and_login(client)
    headers = _auth_headers(account)

    client.put('/api/v1/auth/me', json={
        'email': 'synthetic@example.com', 'first_name': 'Ada', 'last_name': 'Lovelace',
        'phone': '', 'birth_date': '', 'gender': '', 'address': '', 'city': 'Lyon',
        'postal_code': '', 'bio': '',
    }, headers=headers)

    response = client.put('/api/v1/auth/me/style-preferences', json={
        'brands': ['COS', ' '], 'colors': ['Black'], 'occasions': [], 'seasons': [], 'styles': ['Minimal'],
    }, headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body['style_preferences']['taste']['brands'] == ['COS']
    assert body['style_preferences']['taste']['colors'] == ['Black']
    assert body['style_preferences']['profile']['city'] == 'Lyon'


def test_style_preferences_accept_custom_tags_trimmed_capped_and_deduplicated(auth_client):
    """REVISION 3 item 7: colours/styles/brands are free-text, not a fixed enum."""
    client, _, _ = auth_client
    account = _register_and_login(client)
    headers = _auth_headers(account)

    long_value = 'x' * 50
    colors = ['Sage green', ' sage green ', 'SAGE GREEN'] + [f'colour-{i}' for i in range(32)]

    response = client.put('/api/v1/auth/me/style-preferences', json={
        'brands': [f'  {long_value}  '], 'colors': colors, 'occasions': [], 'seasons': [], 'styles': [],
    }, headers=headers)

    assert response.status_code == 200
    taste = response.json()['style_preferences']['taste']
    # Trimmed and truncated to 40 characters.
    assert taste['brands'] == ['x' * 40]
    # Deduplicated case-insensitively (first occurrence's casing kept) and capped at 30 entries.
    assert taste['colors'][0] == 'Sage green'
    assert len(taste['colors']) == 30
