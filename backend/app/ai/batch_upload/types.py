"""Shared types for the batch-upload pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from PIL import Image


@dataclass(frozen=True)
class Box:
    """Crop rectangle as fractions of the source photo, origin top-left."""

    x: float
    y: float
    width: float
    height: float
    label: str = ""


@dataclass(frozen=True)
class Detection:
    items: list[Box]
    contains_person: bool = False


class Detector(Protocol):
    def detect(self, image: Image.Image) -> Detection:
        """Return garment boxes. Raise on a hard detection failure."""


class Segmenter(Protocol):
    def segment(self, crop: Image.Image) -> Image.Image:
        """Return an L-mode mask; 255 is the garment."""


class BackgroundRemover(Protocol):
    def remove_background(self, crop: Image.Image, mask: Image.Image) -> Image.Image:
        """Return an RGBA image with the background transparent."""


class Tagger(Protocol):
    def tag(self, image_bytes: bytes) -> dict:
        """Return the existing garment-analysis fields for one crop."""


@dataclass
class PipelineItem:
    box: Box
    crop_png: bytes
    mask_png: bytes
    cleaned_png: bytes
    tags: dict = field(default_factory=dict)


@dataclass
class PipelineResult:
    failure: str | None = None
    message: str | None = None
    items: list[PipelineItem] = field(default_factory=list)
    original_png: bytes = b""

