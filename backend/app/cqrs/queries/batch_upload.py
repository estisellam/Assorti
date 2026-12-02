"""Batch upload read-side CQRS queries."""

from dataclasses import dataclass
from uuid import UUID

from app.models.user import User


@dataclass(frozen=True, slots=True)
class GetBatchUploadQuery:
    """Return the current state of one batch job."""

    user: User
    job_id: UUID
