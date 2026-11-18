"""Image storage boundary. Local development implementation; object store later."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol
from uuid import UUID

from app.utils.clothing_item_image_storage import (
    delete_clothing_item_image,
    resolve_owned_image_path,
    save_clothing_item_image,
)


class ImageStore(Protocol):
    def save_clothing_image(
        self, user_id: UUID, filename: str, content: bytes
    ) -> str: ...

    def delete_clothing_image(
        self, image_path: str | None, *, user_id: UUID
    ) -> None: ...

    def resolve_path(self, image_path: str, *, user_id: UUID) -> Path | None: ...


class LocalImageStore:
    """Filesystem store behind existing /uploads URLs."""

    def save_clothing_image(self, user_id: UUID, filename: str, content: bytes) -> str:
        return save_clothing_item_image(user_id, filename, content)

    def delete_clothing_image(self, image_path: str | None, *, user_id: UUID) -> None:
        delete_clothing_item_image(image_path, user_id=user_id)

    def resolve_path(self, image_path: str, *, user_id: UUID) -> Path | None:
        return resolve_owned_image_path(image_path, user_id=user_id)
