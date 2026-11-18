"""Category query handlers delegating to CategoryService."""

from app.cqrs.queries.category import GetCategoriesQuery, GetCategoryQuery
from app.schemas.category import CategoryListResponse, CategoryResponse
from app.services.category_service import CategoryService


class GetCategoriesQueryHandler:
    """Handle GetCategoriesQuery via the category service."""

    def __init__(self, category_service: CategoryService) -> None:
        self._category_service = category_service

    def handle(self, query: GetCategoriesQuery) -> CategoryListResponse:
        """Return categories visible to the user."""
        return self._category_service.list_categories(query.user)


class GetCategoryQueryHandler:
    """Handle GetCategoryQuery via the category service."""

    def __init__(self, category_service: CategoryService) -> None:
        self._category_service = category_service

    def handle(self, query: GetCategoryQuery) -> CategoryResponse:
        """Return a single category."""
        return self._category_service.get_category(query.user, query.category_id)
