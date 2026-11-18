"""Future receipt → product resolution. No retailer scraping."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field


class ReceiptLineItem(BaseModel):
    description: str
    quantity: int = 1
    price: float | None = None
    sku: str | None = None
    ean: str | None = None
    color: str | None = None
    size: str | None = None


class ReceiptDocument(BaseModel):
    merchant: str | None = None
    purchased_at: str | None = None
    lines: list[ReceiptLineItem] = Field(default_factory=list)
    source: str = "receipt"


class ResolvedProduct(BaseModel):
    name: str
    brand: str | None = None
    image_url: str | None = None
    color: str | None = None
    size: str | None = None
    metadata: dict[str, str] = Field(default_factory=dict)


class ProductResolver(Protocol):
    def resolve(self, *, sku: str | None = None, ean: str | None = None, url: str | None = None) -> ResolvedProduct | None:
        ...
