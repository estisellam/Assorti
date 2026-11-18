"""VisionProvider: visual extraction only. No wardrobe or personal context."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field

VISION_SCHEMA_VERSION = "v2-compact-visual"


class VisualExtraction(BaseModel):
    """Compact visual JSON plus provenance. Assorti normalizes this next."""

    payload: dict[str, object] = Field(default_factory=dict)
    provider: str
    model: str
    prompt_version: str = VISION_SCHEMA_VERSION
    raw_text: str | None = None


class VisionProvider(Protocol):
    """Extract visual facts from a preprocessed garment image."""

    name: str

    def extract(self, image_bytes: bytes) -> VisualExtraction:
        """Return compact JSON facts. Must not receive wardrobe or PII."""
        ...
