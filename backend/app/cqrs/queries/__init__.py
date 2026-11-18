"""CQRS query objects."""

from app.cqrs.queries.analytics import (
    GetDashboardAnalyticsQuery,
    GetWardrobeAnalyticsQuery,
)
from app.cqrs.queries.auth import GetCurrentUserQuery, GetUserProfileQuery
from app.cqrs.queries.calendar import GetCalendarEventQuery, GetCalendarEventsQuery
from app.cqrs.queries.category import GetCategoriesQuery, GetCategoryQuery
from app.cqrs.queries.clothing import (
    GetClothingItemQuery,
    GetClothingQuery,
    GetWardrobeQuery,
    SearchClothingQuery,
)
from app.cqrs.queries.conversation import GetConversationQuery, ListConversationsQuery
from app.cqrs.queries.outfit import GetOutfitItemsQuery, GetOutfitQuery, GetOutfitsQuery

__all__ = [
    "GetCurrentUserQuery",
    "GetUserProfileQuery",
    "GetCategoriesQuery",
    "GetCategoryQuery",
    "GetWardrobeQuery",
    "GetClothingQuery",
    "GetClothingItemQuery",
    "SearchClothingQuery",
    "GetDashboardAnalyticsQuery",
    "GetWardrobeAnalyticsQuery",
    "GetOutfitsQuery",
    "GetOutfitQuery",
    "GetOutfitItemsQuery",
    "GetCalendarEventsQuery",
    "GetCalendarEventQuery",
    "ListConversationsQuery",
    "GetConversationQuery",
]
