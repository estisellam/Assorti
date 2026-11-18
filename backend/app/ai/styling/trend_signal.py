"""Soft trend ranking signals. Not used on the live recommendation request path."""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field


class TrendSignal(BaseModel):
    trend_name: str
    category: str | None = None
    season: str | None = None
    year: int | None = None
    region: str | None = None
    source: str | None = None
    observed_at: datetime | None = None
    contexts: list[str] = Field(default_factory=list)
    colors: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    silhouettes: list[str] = Field(default_factory=list)
    direction: str | None = None
    confidence: float = 0.0
    source_count: int = 0
    first_seen: datetime | None = None
    last_seen: datetime | None = None
    expires_at: datetime | None = None

    def is_fresh(self, *, now: datetime | None = None) -> bool:
        moment = now or datetime.now(timezone.utc)
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        if self.expires_at is not None:
            expires = self.expires_at if self.expires_at.tzinfo else self.expires_at.replace(tzinfo=timezone.utc)
            return moment <= expires
        observed = self.last_seen or self.first_seen
        if observed is None:
            return False
        if observed.tzinfo is None:
            observed = observed.replace(tzinfo=timezone.utc)
        return (moment - observed).days <= 120
