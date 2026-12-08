"""Authenticated serving of wardrobe and avatar files."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import FileResponse

from app.config.settings import settings
from app.core.dependencies import get_user_repository
from app.core.exceptions import TermsNotAcceptedError
from app.core.security import decode_access_token, decode_image_access_token
from app.repositories.user_repository import UserRepository
from app.utils.clothing_item_image_storage import (
    CLOTHING_ITEMS_UPLOAD_SUBDIR,
    USER_AVATARS_UPLOAD_SUBDIR,
    resolve_local_image_path,
    resolve_owned_image_path,
)

router = APIRouter(tags=["uploads"])


def _subject_from_authorization(authorization: str | None) -> UUID | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = decode_access_token(token)
        return UUID(payload["sub"])
    except (ValueError, KeyError):
        return None


def _subject_from_image_token(token: str | None) -> UUID | None:
    if not token:
        return None
    try:
        payload = decode_image_access_token(token)
        return UUID(payload["sub"])
    except (ValueError, KeyError):
        return None


@router.get("/uploads/{rest:path}")
def serve_upload(
    rest: str,
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    authorization: str | None = Header(default=None),
    token: str | None = None,
) -> FileResponse:
    """Serve a stored file. Production requires the owner JWT unless public uploads are enabled.

    Native clients (mobile) send the bearer token as an Authorization header; the web client
    cannot do that for <img> tags, so it instead passes a short-lived scoped `token` query
    parameter minted via GET /api/v1/auth/image-token.
    """
    public_path = f"/uploads/{rest}"
    resolved = resolve_local_image_path(public_path)
    if resolved is None or not resolved.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    from app.storage.file_inventory import tracked_file_available
    if not tracked_file_available(resolved):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    if settings.allow_public_uploads:
        return FileResponse(resolved)
    parts = rest.split("/")
    owner_id: UUID | None = None
    if len(parts) >= 2 and parts[0] in {CLOTHING_ITEMS_UPLOAD_SUBDIR, USER_AVATARS_UPLOAD_SUBDIR}:
        try:
            owner_id = UUID(parts[1])
        except ValueError:
            owner_id = None
    subject = _subject_from_authorization(authorization) or _subject_from_image_token(token)
    if subject is None or owner_id is None or subject != owner_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authorized")
    account = user_repository.get_by_id(subject)
    if account is None or account.terms_accepted_at is None:
        raise TermsNotAcceptedError()
    from app.ai.cache.account_erasure import require_snapshot_access
    require_snapshot_access(subject)
    owned = resolve_owned_image_path(public_path, user_id=subject, subdir=parts[0])
    if owned is None or not owned.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return FileResponse(owned)
