"""Outfit API controllers (MVC Controller layer).

Routes validate HTTP input, dispatch CQRS commands/queries, and return
response schemas. Business logic remains in the service layer.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.core.dependencies import (
    CurrentUser,
    get_command_dispatcher,
    get_query_dispatcher,
    require_terms_accepted,
)
from app.cqrs.commands.outfit import (
    AddOutfitItemCommand,
    CreateOutfitCommand,
    DeleteOutfitCommand,
    RemoveOutfitItemCommand,
    ToggleFavoriteOutfitCommand,
    UpdateOutfitCommand,
)
from app.cqrs.dispatchers.command_dispatcher import CommandDispatcher
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher
from app.cqrs.queries.outfit import GetOutfitItemsQuery, GetOutfitQuery, GetOutfitsQuery
from app.repositories.outfit_repository import OutfitFilters
from app.schemas.outfit import (
    OutfitCreate,
    OutfitItemCreate,
    OutfitListResponse,
    OutfitResponse,
    OutfitSort,
    OutfitUpdate,
)

router = APIRouter(
    prefix="/outfits",
    tags=["outfits"],
    dependencies=[Depends(require_terms_accepted)],
)


@router.get(
    "",
    response_model=OutfitListResponse,
    summary="List outfits for the authenticated user",
)
def list_outfits(
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
    season: Annotated[str | None, Query()] = None,
    occasion: Annotated[str | None, Query()] = None,
    favorites_only: Annotated[bool | None, Query()] = None,
    sort: Annotated[OutfitSort, Query()] = OutfitSort.NEWEST,
) -> OutfitListResponse:
    """Return the authenticated user's outfits with optional filters."""
    filters = OutfitFilters(
        season=season,
        occasion=occasion,
        favorites_only=favorites_only,
    )
    return query_dispatcher.execute(
        GetOutfitsQuery(user=current_user, filters=filters, sort=sort)
    )


@router.get(
    "/{outfit_id}",
    response_model=OutfitResponse,
    summary="Get an outfit by ID",
)
def get_outfit(
    outfit_id: UUID,
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
) -> OutfitResponse:
    """Return a single outfit owned by the authenticated user."""
    return query_dispatcher.execute(
        GetOutfitQuery(user=current_user, outfit_id=outfit_id)
    )


@router.post(
    "",
    response_model=OutfitResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an outfit",
)
def create_outfit(
    payload: OutfitCreate,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> OutfitResponse:
    """Create a new outfit for the authenticated user."""
    return command_dispatcher.execute(
        CreateOutfitCommand(user=current_user, payload=payload)
    )


@router.put(
    "/{outfit_id}",
    response_model=OutfitResponse,
    summary="Update an outfit",
)
def update_outfit(
    outfit_id: UUID,
    payload: OutfitUpdate,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> OutfitResponse:
    """Update an outfit owned by the authenticated user."""
    updates = payload.model_dump(exclude_unset=True)
    if set(updates.keys()) == {"is_favorite"}:
        return command_dispatcher.execute(
            ToggleFavoriteOutfitCommand(
                user=current_user,
                outfit_id=outfit_id,
                is_favorite=bool(updates["is_favorite"]),
            )
        )
    return command_dispatcher.execute(
        UpdateOutfitCommand(user=current_user, outfit_id=outfit_id, payload=payload)
    )


@router.delete(
    "/{outfit_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an outfit",
)
def delete_outfit(
    outfit_id: UUID,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> None:
    """Delete an outfit owned by the authenticated user."""
    command_dispatcher.execute(
        DeleteOutfitCommand(user=current_user, outfit_id=outfit_id)
    )


@router.get(
    "/{outfit_id}/items",
    response_model=OutfitResponse,
    summary="List clothing items in an outfit",
)
def list_outfit_items(
    outfit_id: UUID,
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
) -> OutfitResponse:
    """Return an outfit with all linked clothing items."""
    return query_dispatcher.execute(
        GetOutfitItemsQuery(user=current_user, outfit_id=outfit_id)
    )


@router.post(
    "/{outfit_id}/items",
    response_model=OutfitResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a clothing item to an outfit",
)
def add_outfit_item(
    outfit_id: UUID,
    payload: OutfitItemCreate,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> OutfitResponse:
    """Add an existing owned clothing item to an owned outfit."""
    return command_dispatcher.execute(
        AddOutfitItemCommand(
            user=current_user,
            outfit_id=outfit_id,
            clothing_item_id=payload.clothing_item_id,
        )
    )


@router.delete(
    "/{outfit_id}/items/{clothing_item_id}",
    response_model=OutfitResponse,
    summary="Remove a clothing item from an outfit",
)
def remove_outfit_item(
    outfit_id: UUID,
    clothing_item_id: UUID,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> OutfitResponse:
    """Remove an owned clothing item from an owned outfit."""
    return command_dispatcher.execute(
        RemoveOutfitItemCommand(
            user=current_user,
            outfit_id=outfit_id,
            clothing_item_id=clothing_item_id,
        )
    )
