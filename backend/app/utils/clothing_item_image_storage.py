"""Local filesystem storage helpers for clothing item images."""

from pathlib import Path
from uuid import UUID

from app.config.settings import PROJECT_ROOT
from app.core.exceptions import (
    ImageTooLargeError,
    InvalidImageReferenceError,
    InvalidImageTypeError,
)

MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/heic",
    "image/heif",
}
UPLOADS_URL_PREFIX = "/uploads"
CLOTHING_ITEMS_UPLOAD_SUBDIR = "clothing-items"
USER_AVATARS_UPLOAD_SUBDIR = "user-avatars"


def get_uploads_root() -> Path:
    """Return the root uploads directory."""
    return PROJECT_ROOT / "uploads"


def get_user_clothing_items_dir(user_id: UUID) -> Path:
    """Return the upload directory for a user's clothing item images."""
    return get_uploads_root() / CLOTHING_ITEMS_UPLOAD_SUBDIR / str(user_id)


def get_user_avatar_dir(user_id: UUID) -> Path:
    """Return the upload directory for a user's profile image."""
    return get_uploads_root() / USER_AVATARS_UPLOAD_SUBDIR / str(user_id)


def validate_image_upload(
    filename: str | None,
    content_type: str | None,
    size: int,
) -> str:
    """Validate uploaded image metadata and return the normalized file extension."""
    if size <= 0:
        raise InvalidImageTypeError()

    if size > MAX_IMAGE_SIZE_BYTES:
        raise ImageTooLargeError()

    extension = Path(filename or "").suffix.lower()
    if not extension and content_type:
        extension = {
            "image/jpeg": ".jpg",
            "image/jpg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
            "image/heic": ".heic",
            "image/heif": ".heif",
        }.get(content_type.lower(), "")
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise InvalidImageTypeError()

    if (
        content_type is not None
        and content_type.lower() not in {"application/octet-stream", ""}
        and content_type.lower() not in ALLOWED_IMAGE_CONTENT_TYPES
    ):
        raise InvalidImageTypeError()

    return extension


def build_public_image_path(user_id: UUID, filename: str) -> str:
    """Build the public URL path stored in the database."""
    return f"{UPLOADS_URL_PREFIX}/{CLOTHING_ITEMS_UPLOAD_SUBDIR}/{user_id}/{filename}"


def build_public_avatar_path(user_id: UUID, filename: str) -> str:
    """Build the public avatar URL path stored in the database."""
    return f"{UPLOADS_URL_PREFIX}/{USER_AVATARS_UPLOAD_SUBDIR}/{user_id}/{filename}"


def _write_active_owner_image(user_id: UUID, destination: Path, content: bytes) -> None:
    """Serialize publication with the durable fence, across application workers.

    If publication wins, deletion fences afterwards and removes the file. If
    erasure wins, no directory or bytes are created. Model/image decoding work
    must remain outside this short transaction.
    """
    from app.storage.file_inventory import publish_file

    key = destination.relative_to(get_uploads_root().resolve()).as_posix()
    publish_file(user_id, key, content)


def save_clothing_item_image(user_id: UUID, filename: str, content: bytes) -> str:
    """Save an image file and return its public path."""
    subdir = CLOTHING_ITEMS_UPLOAD_SUBDIR
    public_path = f"/uploads/{subdir}/{user_id}/{filename}"
    destination = resolve_owned_image_path(public_path, user_id=user_id, subdir=subdir)
    if destination is None:
        raise InvalidImageReferenceError()
    _write_active_owner_image(user_id, destination, content)
    return build_public_image_path(user_id, filename)


def save_user_avatar(user_id: UUID, filename: str, content: bytes) -> str:
    """Save a user profile image and return its public path."""
    subdir = USER_AVATARS_UPLOAD_SUBDIR
    public_path = f"/uploads/{subdir}/{user_id}/{filename}"
    destination = resolve_owned_image_path(public_path, user_id=user_id, subdir=subdir)
    if destination is None:
        raise InvalidImageReferenceError()
    _write_active_owner_image(user_id, destination, content)
    return build_public_avatar_path(user_id, filename)


def resolve_local_image_path(image_path: str) -> Path | None:
    """Resolve a stored public image path to a local filesystem path."""
    if not image_path.startswith(f"{UPLOADS_URL_PREFIX}/"):
        return None

    relative_path = image_path.removeprefix(f"{UPLOADS_URL_PREFIX}/")
    uploads_root = get_uploads_root().resolve()
    local_path = (uploads_root / relative_path).resolve()

    if not local_path.is_relative_to(uploads_root):
        return None

    return local_path


def resolve_owned_image_path(
    image_path: str | None,
    *,
    user_id: UUID,
    subdir: str = CLOTHING_ITEMS_UPLOAD_SUBDIR,
) -> Path | None:
    """Resolve only this owner's files; never follow a link into another scope."""
    if not image_path or subdir not in {
        CLOTHING_ITEMS_UPLOAD_SUBDIR,
        USER_AVATARS_UPLOAD_SUBDIR,
    }:
        return None
    prefix = f"/uploads/{subdir}/{user_id}/"
    if not image_path.startswith(prefix):
        return None
    relative = image_path[len(prefix) :]
    if not relative or any(part in {"", ".", ".."} for part in relative.split("/")):
        return None
    owner_dir = get_uploads_root().resolve() / subdir / str(user_id)
    try:
        if owner_dir.resolve() != owner_dir:
            return None
        path = resolve_local_image_path(image_path)
        if path is not None and path.is_relative_to(owner_dir):
            return path
    except (OSError, ValueError):
        return None
    return None


def require_owned_image_reference(image_path: str | None, *, user_id: UUID) -> None:
    if (
        image_path is not None
        and resolve_owned_image_path(image_path, user_id=user_id) is None
    ):
        raise InvalidImageReferenceError()


def delete_clothing_item_image(image_path: str | None, *, user_id: UUID) -> None:
    """Deletion requires an owner even for previously stored, untrusted paths."""
    path = resolve_owned_image_path(image_path, user_id=user_id)
    if path is not None:
        from app.storage.file_inventory import delete_tracked_file
        key = path.relative_to(get_uploads_root().resolve()).as_posix()
        if not delete_tracked_file(key, user_id) and path.is_file():
            path.unlink(missing_ok=True)


def delete_user_avatar(image_path: str | None, *, user_id: UUID) -> None:
    path = resolve_owned_image_path(
        image_path, user_id=user_id, subdir=USER_AVATARS_UPLOAD_SUBDIR
    )
    if path is not None:
        from app.storage.file_inventory import delete_tracked_file
        key = path.relative_to(get_uploads_root().resolve()).as_posix()
        if not delete_tracked_file(key, user_id) and path.is_file():
            path.unlink(missing_ok=True)


def delete_user_image_files(user_id: UUID) -> None:
    """Erase only the two server-derived owner directories, never referenced paths."""
    import shutil

    root = get_uploads_root().resolve()
    for subdir in (CLOTHING_ITEMS_UPLOAD_SUBDIR, USER_AVATARS_UPLOAD_SUBDIR):
        parent = root / subdir
        if parent.resolve() != parent:
            raise InvalidImageReferenceError()
        directory = parent / str(user_id)
        if directory.is_symlink():
            directory.unlink()  # erase the link, never the other owner's target
        elif directory.exists():
            shutil.rmtree(directory)
