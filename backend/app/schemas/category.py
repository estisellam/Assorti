"""Category request and response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CategoryCreate(BaseModel):
    """Payload for creating a user-owned category."""

    name: str = Field(min_length=1, max_length=100)
    slug: str | None = Field(default=None, min_length=1, max_length=100)
    icon: str | None = Field(default=None, max_length=100)
    sort_order: int = 0


class CategoryUpdate(BaseModel):
    """Payload for updating a user-owned category."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    slug: str | None = Field(default=None, min_length=1, max_length=100)
    icon: str | None = Field(default=None, max_length=100)
    sort_order: int | None = None


class CategoryResponse(BaseModel):
    """Public category representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    icon: str | None = None
    sort_order: int
    is_system: bool
    created_at: datetime


class CategoryListResponse(BaseModel):
    """List wrapper for categories."""

    items: list[CategoryResponse]
    total: int
