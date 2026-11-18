"""Clothing query handlers delegating to ClothingItemService."""

from app.cqrs.queries.clothing import (
    GetClothingQuery,
    GetWardrobeQuery,
    SearchClothingQuery,
)
from app.schemas.clothing_item import ClothingItemListResponse, ClothingItemResponse
from app.services.clothing_item_service import ClothingItemService


class GetWardrobeQueryHandler:
    """Handle GetWardrobeQuery via the clothing item service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, query: GetWardrobeQuery) -> ClothingItemListResponse:
        """Return the user's wardrobe listing."""
        return self._clothing_item_service.list_items(
            query.user,
            query.filters,
            query.sort,
        )


class GetClothingQueryHandler:
    """Handle GetClothingQuery via the clothing item service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, query: GetClothingQuery) -> ClothingItemResponse:
        """Return a single clothing item."""
        return self._clothing_item_service.get_item(query.user, query.item_id)


class SearchClothingQueryHandler:
    """Handle SearchClothingQuery via the clothing item service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, query: SearchClothingQuery) -> ClothingItemListResponse:
        """Search clothing items with filters."""
        return self._clothing_item_service.list_items(
            query.user,
            query.filters,
            query.sort,
        )
