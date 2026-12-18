"""Category API controllers (MVC Controller layer).

Routes validate HTTP input, dispatch CQRS commands/queries, and return
response schemas. Business logic remains in the service layer.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.core.dependencies import (
    CurrentUser,
    get_command_dispatcher,
    get_query_dispatcher,
    require_terms_accepted,
)
from app.cqrs.commands.category import (
    CreateCategoryCommand,
    DeleteCategoryCommand,
    UpdateCategoryCommand,
)
from app.cqrs.dispatchers.command_dispatcher import CommandDispatcher
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher
from app.cqrs.queries.category import GetCategoriesQuery, GetCategoryQuery
from app.schemas.category import (
    CategoryCreate,
    CategoryListResponse,
    CategoryResponse,
    CategoryUpdate,
)

router = APIRouter(
    prefix="/categories",
    tags=["categories"],
    dependencies=[Depends(require_terms_accepted)],
)


@router.get(
    "",
    response_model=CategoryListResponse,
    summary="List categories visible to the authenticated user",
)
def list_categories(
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
) -> CategoryListResponse:
    """Return system categories and categories owned by the authenticated user."""
    return query_dispatcher.execute(GetCategoriesQuery(user=current_user))


@router.get(
    "/{category_id}",
    response_model=CategoryResponse,
    summary="Get a category by ID",
)
def get_category(
    category_id: UUID,
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
) -> CategoryResponse:
    """Return a system category or user-owned category."""
    return query_dispatcher.execute(
        GetCategoryQuery(user=current_user, category_id=category_id)
    )


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a category",
)
def create_category(
    payload: CategoryCreate,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> CategoryResponse:
    """Create a category owned by the authenticated user."""
    return command_dispatcher.execute(
        CreateCategoryCommand(user=current_user, payload=payload)
    )


@router.put(
    "/{category_id}",
    response_model=CategoryResponse,
    summary="Update a category",
)
def update_category(
    category_id: UUID,
    payload: CategoryUpdate,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> CategoryResponse:
    """Update a category owned by the authenticated user."""
    return command_dispatcher.execute(
        UpdateCategoryCommand(
            user=current_user,
            category_id=category_id,
            payload=payload,
        )
    )


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a category",
)
def delete_category(
    category_id: UUID,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> None:
    """Delete a category owned by the authenticated user."""
    command_dispatcher.execute(
        DeleteCategoryCommand(user=current_user, category_id=category_id)
    )
