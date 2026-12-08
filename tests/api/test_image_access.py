"""Browser <img> tags cannot send an Authorization header, so /uploads also accepts a
short-lived scoped image token (minted via GET /auth/image-token) as a query parameter.
Covers both auth paths plus the token's scope/ownership/expiry boundaries.
"""
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from starlette.exceptions import HTTPException

from app.api.auth import router as auth_router
from app.api.uploads import router as uploads_router
from app.core.dependencies import get_user_repository
from app.core.exception_handlers import (
    app_error_handler,
    http_exception_handler,
    unexpected_error_handler,
    validation_error_handler,
)
from app.core.exceptions import AppError
from app.core.security import create_access_token, create_image_access_token
from app.repositories.user_repository import UserRepository


@pytest.fixture
def uploads_app(db_session):
    app = FastAPI()
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(uploads_router, prefix="/api/v1")
    app.dependency_overrides[get_user_repository] = lambda: UserRepository(db_session)
    for kind, handler in (
        (AppError, app_error_handler),
        (HTTPException, http_exception_handler),
        (RequestValidationError, validation_error_handler),
        (Exception, unexpected_error_handler),
    ):
        app.add_exception_handler(kind, handler)
    return app


@pytest.fixture
def uploads_client(uploads_app, tmp_path, monkeypatch):
    import app.utils.clothing_item_image_storage as storage

    uploads_root = tmp_path / "uploads"
    uploads_root.mkdir()
    monkeypatch.setattr(storage, "get_uploads_root", lambda: uploads_root)

    with TestClient(uploads_app, raise_server_exceptions=False) as client:
        yield client, uploads_root


def _write_owned_image(uploads_root, user_id):
    directory = uploads_root / "clothing-items" / str(user_id)
    directory.mkdir(parents=True)
    path = directory / "garment.jpg"
    path.write_bytes(b"fake-jpeg-bytes")
    return f"/uploads/clothing-items/{user_id}/garment.jpg"


def test_image_token_endpoint_mints_a_scoped_token_for_the_caller(uploads_client, primary_user):
    client, _ = uploads_client
    access_token = create_access_token(primary_user.id)

    response = client.get(
        "/api/v1/auth/image-token", headers={"Authorization": f"Bearer {access_token}"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["expires_in"] > 0
    from app.core.security import decode_image_access_token

    assert decode_image_access_token(body["token"])["sub"] == str(primary_user.id)


def test_image_token_authenticates_an_img_tag_style_request(uploads_client, primary_user):
    client, uploads_root = uploads_client
    public_path = _write_owned_image(uploads_root, primary_user.id)
    token = create_image_access_token(primary_user.id)

    response = client.get(f"/api/v1{public_path}?token={token}")

    assert response.status_code == 200
    assert response.content == b"fake-jpeg-bytes"


def test_bearer_header_still_works_for_mobile_clients(uploads_client, primary_user):
    client, uploads_root = uploads_client
    public_path = _write_owned_image(uploads_root, primary_user.id)
    access_token = create_access_token(primary_user.id)

    response = client.get(
        f"/api/v1{public_path}", headers={"Authorization": f"Bearer {access_token}"}
    )

    assert response.status_code == 200


def test_image_token_for_a_different_owner_is_rejected(uploads_client, primary_user, secondary_user):
    client, uploads_root = uploads_client
    public_path = _write_owned_image(uploads_root, primary_user.id)
    token = create_image_access_token(secondary_user.id)

    response = client.get(f"/api/v1{public_path}?token={token}")

    assert response.status_code == 401


def test_expired_image_token_is_rejected(uploads_client, primary_user):
    client, uploads_root = uploads_client
    public_path = _write_owned_image(uploads_root, primary_user.id)
    token = create_image_access_token(primary_user.id, expires_delta=timedelta(seconds=-1))

    response = client.get(f"/api/v1{public_path}?token={token}")

    assert response.status_code == 401


def test_primary_access_token_is_not_accepted_as_an_image_token(uploads_client, primary_user):
    """The scoped image token is distinct from the primary bearer token by design:
    a leaked image URL must not grant full account access."""
    client, uploads_root = uploads_client
    public_path = _write_owned_image(uploads_root, primary_user.id)
    access_token = create_access_token(primary_user.id)

    response = client.get(f"/api/v1{public_path}?token={access_token}")

    assert response.status_code == 401


def test_image_token_is_rejected_as_an_account_session(uploads_client, primary_user):
    client, _ = uploads_client
    image_token = create_image_access_token(primary_user.id)

    from app.core.security import decode_access_token

    with pytest.raises(ValueError):
        decode_access_token(image_token)

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {image_token}"},
    )
    assert response.status_code == 401


def test_upload_is_forbidden_before_terms_are_accepted(uploads_client, user_repository):
    client, uploads_root = uploads_client
    account = user_repository.create(
        email="pending-terms@example.com",
        password_hash="hash",
        display_name="Pending",
    )
    public_path = _write_owned_image(uploads_root, account.id)
    token = create_image_access_token(account.id)

    response = client.get(f"/api/v1{public_path}?token={token}")

    assert response.status_code == 403


def test_no_credentials_is_rejected(uploads_client, primary_user):
    client, uploads_root = uploads_client
    public_path = _write_owned_image(uploads_root, primary_user.id)

    response = client.get(f"/api/v1{public_path}")

    assert response.status_code == 401
