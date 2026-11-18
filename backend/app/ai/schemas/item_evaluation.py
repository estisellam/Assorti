"""Metadata for evaluating a new clothing item without computer vision."""

from pydantic import BaseModel, Field


class ItemEvaluationMetadata(BaseModel):
    """Structured item details supplied by the user for wardrobe fit analysis."""

    category: str = Field(min_length=1, max_length=100)
    color: str = Field(min_length=1, max_length=100)
    season: str | None = Field(default=None, max_length=50)
    occasion: str | None = Field(default=None, max_length=100)
    style: str | None = Field(default=None, max_length=100)
    brand: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
