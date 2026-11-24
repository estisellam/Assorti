"""Clothing command handlers delegating to ClothingItemService."""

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
from app.schemas.clothing_item import ClothingItemResponse, ClothingItemUpdate
from app.services.clothing_item_service import ClothingItemService


class CreateClothingCommandHandler:
    """Handle CreateClothingCommand via the clothing item service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, command: CreateClothingCommand) -> ClothingItemResponse:
        """Create a clothing item."""
        return self._clothing_item_service.create_item(command.user, command.payload)


class UpdateClothingCommandHandler:
    """Handle UpdateClothingCommand via the clothing item service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, command: UpdateClothingCommand) -> ClothingItemResponse:
        """Update a clothing item."""
        return self._clothing_item_service.update_item(
            command.user,
            command.item_id,
            command.payload,
        )


class DeleteClothingCommandHandler:
    """Handle DeleteClothingCommand via the clothing item service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, command: DeleteClothingCommand) -> None:
        """Delete a clothing item."""
        self._clothing_item_service.delete_item(command.user, command.item_id)


class ToggleFavoriteCommandHandler:
    """Handle ToggleFavoriteCommand via the clothing item service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, command: ToggleFavoriteCommand) -> ClothingItemResponse:
        """Set the clothing item favorite flag."""
        return self._clothing_item_service.update_item(
            command.user,
            command.item_id,
            ClothingItemUpdate(is_favorite=command.is_favorite),
        )


# Backward-compatible alias.
FavoriteClothingCommandHandler = ToggleFavoriteCommandHandler


class UploadClothingImageCommandHandler:
    """Handle UploadClothingImageCommand via the clothing item service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, command: UploadClothingImageCommand) -> ClothingItemResponse:
        """Upload or replace a clothing item image."""
        return self._clothing_item_service.upload_image(
            user=command.user,
            item_id=command.item_id,
            filename=command.filename,
            content_type=command.content_type,
            content=command.content,
        )


class RemoveClothingImageCommandHandler:
    """Handle RemoveClothingImageCommand via the clothing item service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, command: RemoveClothingImageCommand) -> ClothingItemResponse:
        """Remove a clothing item's image."""
        return self._clothing_item_service.remove_image(command.user, command.item_id)


class UpdateClothingImageCropCommandHandler:
    """Handle UpdateClothingImageCropCommand via the clothing item service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, command: UpdateClothingImageCropCommand) -> ClothingItemResponse:
        """Set or clear the crop rectangle for a clothing item's image."""
        return self._clothing_item_service.update_image_crop(
            command.user,
            command.item_id,
            command.crop,
        )


class UpdateClothingFashionMetadataCommandHandler:
    """Handle UpdateClothingFashionMetadataCommand via the clothing item service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(
        self,
        command: UpdateClothingFashionMetadataCommand,
    ) -> ClothingItemResponse:
        """Persist reviewed fashion metadata."""
        return self._clothing_item_service.update_fashion_metadata(
            command.user,
            command.item_id,
            command.payload,
        )


class ReanalyzeClothingCommandHandler:
    """Handle ReanalyzeClothingCommand via the clothing item service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, command: ReanalyzeClothingCommand) -> ClothingItemResponse:
        """Re-analyze a clothing item."""
        return self._clothing_item_service.reanalyze_item(command.user, command.item_id)
