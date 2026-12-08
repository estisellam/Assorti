"""HTTP audit using actual routers/dispatchers and an isolated SQLite database."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.api import auth, clothing_items, uploads
from app.core import dependencies as deps
from app.core.exception_handlers import (
    app_error_handler,
    database_error_handler,
    http_exception_handler,
    validation_error_handler,
)
from app.core.exceptions import AppError
from app.cqrs.registration import build_command_dispatcher, build_query_dispatcher
from app.database.database import Base
from app.events.projections import ClothingItemProjection, OutfitProjection
from app.models.category import Category
from app.repositories.category_repository import CategoryRepository
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.event_repository import EventRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.clothing_item_service import ClothingItemService
from app.services.event_store_service import EventStoreService
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from starlette.exceptions import HTTPException


@pytest.fixture
def api(tmp_path, monkeypatch):
    import app.utils.clothing_item_image_storage as storage

    monkeypatch.setattr(storage, "get_uploads_root", lambda: tmp_path)
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    from app.ai.cache import durable_erasure
    from sqlalchemy.orm import sessionmaker
    monkeypatch.setattr(durable_erasure, "session_factory", lambda: sessionmaker(bind=engine))
    session = Session(engine)
    store = EventStoreService(
        EventRepository(session),
        ClothingItemProjection(session),
        OutfitProjection(session),
    )
    users = UserRepository(session)
    auth_service = AuthService(users, store)
    clothing = ClothingItemService(
        ClothingItemRepository(session), CategoryRepository(session), event_store=store
    )
    category = Category(id=uuid4(), name="QA Tops", slug="qa-tops", is_system=True)
    session.add(category)
    session.commit()
    services = dict(
        auth_service=auth_service,
        clothing_item_service=clothing,
        category_service=None,
        outfit_service=None,
        calendar_event_service=None,
        conversation_service=None,
    )
    command = build_command_dispatcher(**services, adelle_service=None)
    query = build_query_dispatcher(
        **services,
        get_dashboard_analytics_handler=SimpleNamespace(handle=lambda _: None),
    )
    app = FastAPI()
    for router in (auth.router, clothing_items.router):
        app.include_router(router, prefix="/api/v1")
    app.include_router(uploads.router)
    for kind, handler in (
        (AppError, app_error_handler),
        (DBAPIError, database_error_handler),
        (RequestValidationError, validation_error_handler),
        (HTTPException, http_exception_handler),
    ):
        app.add_exception_handler(kind, handler)
    app.dependency_overrides[deps.get_command_dispatcher] = lambda: command
    app.dependency_overrides[deps.get_query_dispatcher] = lambda: query
    app.dependency_overrides[deps.get_user_repository] = lambda: users
    client = TestClient(app, raise_server_exceptions=False)
    try:
        yield client, str(category.id)
    finally:
        client.close()
        session.close()
        engine.dispose()


def account(client, name):
    payload = dict(
        email=f"{name}@example.com", password="synthetic-password", display_name=name
    )
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 200
    headers = {"Authorization": "Bearer " + response.json()["access_token"]}
    assert client.post("/api/v1/auth/me/consent", headers=headers).status_code == 200
    return headers


def test_http_registration_login_bad_credentials_and_user_isolation(api):
    client, category = api
    a = account(client, "qa-a")
    b = account(client, "qa-b")
    assert (
        client.post(
            "/api/v1/auth/login", json=dict(email="qa-a@example.com", password="wrong")
        ).status_code
        == 401
    )
    assert client.get("/api/v1/auth/me").status_code == 401
    response = client.post(
        "/api/v1/clothing-items",
        headers=a,
        json=dict(name="synthetic garment", category_id=category),
    )
    assert response.status_code == 201
    item_id = response.json()["id"]
    assert client.get(f"/api/v1/clothing-items/{item_id}", headers=b).status_code == 404
    assert (
        client.put(
            f"/api/v1/clothing-items/{item_id}", headers=b, json={"name": "stolen"}
        ).status_code
        == 404
    )
    assert (
        client.delete(f"/api/v1/clothing-items/{item_id}", headers=b).status_code == 404
    )
    assert client.get("/api/v1/clothing-items", headers=b).json()["total"] == 0
    assert (
        client.delete(f"/api/v1/clothing-items/{item_id}", headers=a).status_code == 204
    )


def test_http_long_password_never_returns_500(api):
    client, _ = api
    response = client.post(
        "/api/v1/auth/register",
        json=dict(email="qa-long@example.com", password="a" * 73, display_name="QA"),
    )
    assert response.status_code in (201, 422), f"Unexpected HTTP {response.status_code}"


def test_http_null_name_is_validation_error(api):
    client, category = api
    headers = account(client, "qa-null")
    item = client.post(
        "/api/v1/clothing-items",
        headers=headers,
        json=dict(name="synthetic", category_id=category),
    ).json()
    response = client.put(
        f'/api/v1/clothing-items/{item["id"]}', headers=headers, json={"name": None}
    )
    assert (
        response.status_code == 422
    ), f"Unexpected HTTP {response.status_code}: {response.text}"


def test_invalid_extension_is_rejected_before_analysis(api):
    client, category = api
    headers = account(client, "qa-image")
    item = client.post(
        "/api/v1/clothing-items",
        headers=headers,
        json=dict(name="synthetic", category_id=category),
    ).json()
    response = client.post(
        f'/api/v1/clothing-items/{item["id"]}/image',
        headers=headers,
        files={"image": ("bad.txt", b"not an image", "text/plain")},
    )
    assert response.status_code == 422


def test_conflicting_metadata_is_rejected(api):
    client, category = api
    headers = account(client, "qa-conflict")
    item = client.post(
        "/api/v1/clothing-items",
        headers=headers,
        json=dict(name="synthetic", category_id=category),
    ).json()
    response = client.put(
        f'/api/v1/clothing-items/{item["id"]}/fashion-metadata',
        headers=headers,
        json={"fashion_metadata": {"engine_bucket": "dress", "subcategory": "t_shirt"}},
    )
    assert response.status_code == 422


def test_deleted_account_cannot_use_previous_token_for_profile(api):
    client, _ = api
    headers = account(client, "qa-delete")
    assert client.delete("/api/v1/auth/me", headers=headers).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_interrupted_erasure_denies_profile_media_and_login_but_allows_delete_retry(api, monkeypatch):
    import app.utils.clothing_item_image_storage as storage
    from app.ai.cache import durable_erasure
    from app.models.account_lifecycle import AccountLifecycle
    from uuid import UUID
    client, _ = api
    headers = account(client, 'synthetic-erasure-retry')
    owner = client.get('/api/v1/auth/me', headers=headers).json()['id']
    directory = storage.get_uploads_root() / 'clothing-items' / owner
    directory.mkdir(parents=True)
    (directory/'synthetic.jpg').write_bytes(b'synthetic-private-image')
    original = storage.delete_user_image_files
    def fail(_):
        raise OSError('synthetic cleanup failure')
    monkeypatch.setattr(storage, 'delete_user_image_files', fail)
    assert client.delete('/api/v1/auth/me', headers=headers).status_code == 500
    with durable_erasure.session_factory()() as session:
        assert session.get(AccountLifecycle, UUID(owner)).state == 'erasing'
    assert client.get('/api/v1/auth/me', headers=headers).status_code == 401
    assert client.get(f'/uploads/clothing-items/{owner}/synthetic.jpg', headers=headers).status_code == 401
    assert client.post('/api/v1/auth/login',json={
        'email':'synthetic-erasure-retry@example.com','password':'synthetic-password',
    }).status_code != 200
    monkeypatch.setattr(storage, 'delete_user_image_files', original)
    assert client.delete('/api/v1/auth/me', headers=headers).status_code == 204
    assert not directory.exists()
