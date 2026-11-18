"""Analytics read-side CQRS queries."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class GetDashboardAnalyticsQuery:
    """Return wardrobe dashboard analytics for the authenticated user."""

    user_id: UUID


# University / documentation alias.
GetWardrobeAnalyticsQuery = GetDashboardAnalyticsQuery
