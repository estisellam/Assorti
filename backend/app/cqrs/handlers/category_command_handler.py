"""Category command handlers delegating to CategoryService."""

from app.cqrs.commands.category import (
    CreateCategoryCommand,
    DeleteCategoryCommand,
    UpdateCategoryCommand,
)
from app.schemas.category import CategoryResponse
from app.services.category_service import CategoryService


class CreateCategoryCommandHandler:
    """Handle CreateCategoryCommand via the category service."""

    def __init__(self, category_service: CategoryService) -> None:
        self._category_service = category_service

    def handle(self, command: CreateCategoryCommand) -> CategoryResponse:
        """Create a category."""
        return self._category_service.create_category(command.user, command.payload)


class UpdateCategoryCommandHandler:
    """Handle UpdateCategoryCommand via the category service."""

    def __init__(self, category_service: CategoryService) -> None:
        self._category_service = category_service

    def handle(self, command: UpdateCategoryCommand) -> CategoryResponse:
        """Update a category."""
        return self._category_service.update_category(
            command.user,
            command.category_id,
            command.payload,
        )


class DeleteCategoryCommandHandler:
    """Handle DeleteCategoryCommand via the category service."""

    def __init__(self, category_service: CategoryService) -> None:
        self._category_service = category_service

    def handle(self, command: DeleteCategoryCommand) -> None:
        """Delete a category."""
        self._category_service.delete_category(command.user, command.category_id)
