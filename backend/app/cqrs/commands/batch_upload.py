"""Batch upload write-side CQRS commands."""

from dataclasses import dataclass
from uuid import UUID

from app.models.user import User


@dataclass(frozen=True, slots=True)
class StartBatchUploadCommand:
    """Start detection for one photo of several garments."""

    user: User
    filename: str | None
    content_type: str | None
    content: bytes


@dataclass(frozen=True, slots=True)
class SaveBatchUploadCommand:
    """Save the garments the user kept from a finished batch."""

    user: User
    job_id: UUID
    items: tuple[dict, ...]
