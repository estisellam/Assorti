"""Clothing item API controllers (MVC Controller layer).

Routes validate HTTP input, dispatch CQRS commands/queries, and return
response schemas. Business logic remains in the service layer.
"""

import logging
import time
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile, status

from app.core.dependencies import (
    CurrentUser,
    get_command_dispatcher,
    get_query_dispatcher,
    require_terms_accepted,
)
from app.cqrs.commands.clothing import (
    CreateClothingCommand,
    DeleteClothingCommand,
    ReanalyzeClothingCommand,
    RemoveClothingImageCommand,
    ToggleFavoriteCommand,
    UpdateClothingCommand,
    UpdateClothingFashionMetadataCommand,
    UpdateClothingImageCropCommand,
    UploadClothingImageCommand,
)
from app.cqrs.dispatchers.command_dispatcher import CommandDispatcher
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher
from app.cqrs.queries.clothing import (
    GetClothingQuery,
    GetWardrobeQuery,
    SearchClothingQuery,
)
from app.repositories.clothing_item_repository import ClothingItemFilters
from app.schemas.clothing_item import (
    ClothingItemCreate,
    ClothingItemListResponse,
    ClothingItemResponse,
    ClothingItemSort,
    ClothingItemUpdate,
    GarmentFashionMetadataUpdate,
    ImageCrop,
)

router = APIRouter(
    prefix="/clothing-items",
    tags=["clothing-items"],
    dependencies=[Depends(require_terms_accepted)],
)
logger = logging.getLogger(__name__)


def _has_search_filters(filters: ClothingItemFilters) -> bool:
    """Return True when any clothing search filter is active."""
    return any(
        (
            filters.category_id is not None,
            filters.color is not None,
            filters.season is not None,
            filters.occasion is not None,
            filters.favorites_only is not None,
        )
    )


@router.get(
    "",
    response_model=ClothingItemListResponse,
    summary="List clothing items for the authenticated user",
)
def list_clothing_items(
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
    category_id: Annotated[UUID | None, Query(alias="category")] = None,
    color: Annotated[str | None, Query()] = None,
    season: Annotated[str | None, Query()] = None,
    occasion: Annotated[str | None, Query()] = None,
    favorites_only: Annotated[bool | None, Query()] = None,
    sort: Annotated[ClothingItemSort, Query()] = ClothingItemSort.NEWEST,
) -> ClothingItemListResponse:
    """Return the authenticated user's clothing items with optional filters."""
    filters = ClothingItemFilters(
        category_id=category_id,
        color=color,
        season=season,
        occasion=occasion,
        favorites_only=favorites_only,
    )
    if _has_search_filters(filters):
        query = SearchClothingQuery(user=current_user, filters=filters, sort=sort)
    else:
        query = GetWardrobeQuery(user=current_user, filters=filters, sort=sort)
    return query_dispatcher.execute(query)


@router.get(
    "/{item_id}",
    response_model=ClothingItemResponse,
    summary="Get a clothing item by ID",
)
def get_clothing_item(
    item_id: UUID,
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
) -> ClothingItemResponse:
    """Return a single clothing item owned by the authenticated user."""
    return query_dispatcher.execute(GetClothingQuery(user=current_user, item_id=item_id))


@router.post(
    "",
    response_model=ClothingItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a clothing item",
)
def create_clothing_item(
    payload: ClothingItemCreate,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> ClothingItemResponse:
    """Create a new clothing item for the authenticated user."""
    return command_dispatcher.execute(
        CreateClothingCommand(user=current_user, payload=payload)
    )


@router.put(
    "/{item_id}",
    response_model=ClothingItemResponse,
    summary="Update a clothing item",
)
def update_clothing_item(
    item_id: UUID,
    payload: ClothingItemUpdate,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> ClothingItemResponse:
    """Update a clothing item owned by the authenticated user."""
    updates = payload.model_dump(exclude_unset=True)
    if set(updates.keys()) == {"is_favorite"}:
        return command_dispatcher.execute(
            ToggleFavoriteCommand(
                user=current_user,
                item_id=item_id,
                is_favorite=bool(updates["is_favorite"]),
            )
        )
    return command_dispatcher.execute(
        UpdateClothingCommand(user=current_user, item_id=item_id, payload=payload)
    )


@router.post(
    "/{item_id}/image",
    response_model=ClothingItemResponse,
    summary="Upload or replace a clothing item image",
)
async def upload_clothing_item_image(
    item_id: UUID,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
    image: Annotated[UploadFile, File(...)],
) -> ClothingItemResponse:
    """Upload an image for a clothing item owned by the authenticated user."""
    started = time.perf_counter()
    read_started = time.perf_counter()
    content = await image.read()
    read_ms = int((time.perf_counter() - read_started) * 1000)
    result = command_dispatcher.execute(
        UploadClothingImageCommand(
            user=current_user,
            item_id=item_id,
            filename=image.filename,
            content_type=image.content_type,
            content=content,
        )
    )
    logger.info(
        "garment_vision_upload_request_timing item_id=%s upload_read_ms=%s total_api_ms=%s",
        item_id,
        read_ms,
        int((time.perf_counter() - started) * 1000),
    )
    return result


@router.put(
    "/{item_id}/image/crop",
    response_model=ClothingItemResponse,
    summary="Set or clear the crop rectangle for a clothing item's image",
)
def update_clothing_item_image_crop(
    item_id: UUID,
    crop: ImageCrop | None,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> ClothingItemResponse:
    """Apply (or, with a null body, clear) a non-destructive crop on an item's image."""
    return command_dispatcher.execute(
        UpdateClothingImageCropCommand(user=current_user, item_id=item_id, crop=crop)
    )


@router.delete(
    "/{item_id}/image",
    response_model=ClothingItemResponse,
    summary="Remove a clothing item's image",
)
def remove_clothing_item_image(
    item_id: UUID,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> ClothingItemResponse:
    """Remove the image for a clothing item owned by the authenticated user."""
    return command_dispatcher.execute(
        RemoveClothingImageCommand(user=current_user, item_id=item_id)
    )


@router.put(
    "/{item_id}/fashion-metadata",
    response_model=ClothingItemResponse,
    summary="Save reviewed fashion metadata for a clothing item",
)
def update_clothing_item_fashion_metadata(
    item_id: UUID,
    payload: GarmentFashionMetadataUpdate,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> ClothingItemResponse:
    """Persist user-reviewed fashion metadata for a clothing item."""
    return command_dispatcher.execute(
        UpdateClothingFashionMetadataCommand(
            user=current_user,
            item_id=item_id,
            payload=payload,
        )
    )


@router.post(
    "/{item_id}/reanalyze",
    response_model=ClothingItemResponse,
    summary="Re-run garment analysis for a clothing item",
)
def reanalyze_clothing_item(
    item_id: UUID,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> ClothingItemResponse:
    """Re-analyze a clothing item image and refresh stored fashion metadata."""
    return command_dispatcher.execute(
        ReanalyzeClothingCommand(user=current_user, item_id=item_id)
    )


@router.delete(
    "/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a clothing item",
)
def delete_clothing_item(
    item_id: UUID,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> None:
    """Delete a clothing item owned by the authenticated user."""
    command_dispatcher.execute(DeleteClothingCommand(user=current_user, item_id=item_id))
