"""Calendar day assignment request and response schemas."""

from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field


class CalendarEntryAssign(BaseModel):
    """Payload for assigning a saved outfit to a day."""

    outfit_id: UUID


class CalendarEntryResponse(BaseModel):
    """A day that has a saved outfit."""

    id: UUID
    date: date
    outfit_id: UUID
    outfit_name: str
    thumbnail_path: str | None = None


class CalendarEntryListResponse(BaseModel):
    """Assignments for one month."""

    items: list[CalendarEntryResponse]
    total: int = Field(ge=0)
