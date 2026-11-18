"""Outfit query handlers delegating to OutfitService."""

from app.cqrs.queries.outfit import GetOutfitItemsQuery, GetOutfitQuery, GetOutfitsQuery
from app.schemas.outfit import OutfitListResponse, OutfitResponse
from app.services.outfit_service import OutfitService


class GetOutfitsQueryHandler:
    """Handle GetOutfitsQuery via the outfit service."""

    def __init__(self, outfit_service: OutfitService) -> None:
        self._outfit_service = outfit_service

    def handle(self, query: GetOutfitsQuery) -> OutfitListResponse:
        """Return the user's outfits."""
        return self._outfit_service.list_outfits(query.user, query.filters, query.sort)


class GetOutfitQueryHandler:
    """Handle GetOutfitQuery via the outfit service."""

    def __init__(self, outfit_service: OutfitService) -> None:
        self._outfit_service = outfit_service

    def handle(self, query: GetOutfitQuery) -> OutfitResponse:
        """Return a single outfit."""
        return self._outfit_service.get_outfit(query.user, query.outfit_id)


class GetOutfitItemsQueryHandler:
    """Handle GetOutfitItemsQuery via the outfit service."""

    def __init__(self, outfit_service: OutfitService) -> None:
        self._outfit_service = outfit_service

    def handle(self, query: GetOutfitItemsQuery) -> OutfitResponse:
        """Return an outfit with linked clothing items."""
        return self._outfit_service.list_outfit_items(query.user, query.outfit_id)
