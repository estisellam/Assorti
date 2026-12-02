"""Batch upload command handlers."""

from app.cqrs.commands.batch_upload import (
    SaveBatchUploadCommand,
    StartBatchUploadCommand,
)
from app.schemas.clothing_item import ClothingItemResponse
from app.services.batch_upload_service import BatchJob, BatchUploadService
from app.services.clothing_item_service import ClothingItemService


class StartBatchUploadCommandHandler:
    """Handle StartBatchUploadCommand via the batch upload service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, command: StartBatchUploadCommand) -> BatchJob:
        """Queue one photo for detection."""
        service = BatchUploadService(self._clothing_item_service)
        return service.start(
            command.user,
            command.filename,
            command.content_type,
            command.content,
        )


class SaveBatchUploadCommandHandler:
    """Handle SaveBatchUploadCommand via the batch upload service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, command: SaveBatchUploadCommand) -> list[ClothingItemResponse]:
        """Create wardrobe items for the kept detections."""
        service = BatchUploadService(self._clothing_item_service)
        return service.save(command.user, command.job_id, list(command.items))
