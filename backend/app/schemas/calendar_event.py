"""Calendar event request and response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CalendarEventCreate(BaseModel):
    """Payload for creating a calendar event."""

    title: str = Field(min_length=1, max_length=255)
    starts_at: datetime
    all_day: bool = False
    occasion: str = Field(min_length=1, max_length=100)
    location: str | None = Field(default=None, max_length=255)
    dress_code: str | None = Field(default=None, max_length=100)
    notes: str | None = None
    outfit_id: UUID | None = None


class CalendarEventUpdate(BaseModel):
    """Payload for updating a calendar event."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    starts_at: datetime | None = None
    all_day: bool | None = None
    occasion: str | None = Field(default=None, min_length=1, max_length=100)
    location: str | None = Field(default=None, max_length=255)
    dress_code: str | None = Field(default=None, max_length=100)
    notes: str | None = None
    outfit_id: UUID | None = None


class CalendarEventResponse(BaseModel):
    """Public calendar event representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    starts_at: datetime
    all_day: bool
    occasion: str
    location: str | None = None
    dress_code: str | None = None
    notes: str | None = None
    outfit_id: UUID | None = None
    linked_outfit_name: str | None = None
    date_label: str
    created_at: datetime
    updated_at: datetime


class CalendarEventListResponse(BaseModel):
    """List wrapper for calendar events."""

    items: list[CalendarEventResponse]
    total: int
