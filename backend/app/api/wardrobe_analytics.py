"""Wardrobe analytics API controllers (MVC Controller layer)."""

from __future__ import annotations

from typing import Annotated

from app.core.dependencies import CurrentUser, get_query_dispatcher, require_terms_accepted
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher
from app.cqrs.queries.analytics import GetDashboardAnalyticsQuery
from app.schemas.wardrobe_analytics import WardrobeDashboardAnalyticsResponse
from fastapi import APIRouter, Depends

router = APIRouter(
    prefix="/wardrobe",
    tags=["wardrobe-analytics"],
    dependencies=[Depends(require_terms_accepted)],
)


@router.get(
    "/analytics",
    response_model=WardrobeDashboardAnalyticsResponse,
    summary="Return wardrobe analytics for the authenticated user's dashboard",
)
def get_wardrobe_analytics(
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
) -> WardrobeDashboardAnalyticsResponse:
    """Build dashboard analytics using the CQRS read model."""
    return query_dispatcher.execute(
        GetDashboardAnalyticsQuery(user_id=current_user.id)
    )
