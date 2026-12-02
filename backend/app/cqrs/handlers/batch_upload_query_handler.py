"""Batch upload query handlers."""

from app.cqrs.queries.batch_upload import GetBatchUploadQuery
from app.services.batch_upload_service import BatchJob, BatchUploadService
from app.services.clothing_item_service import ClothingItemService


class GetBatchUploadQueryHandler:
    """Handle GetBatchUploadQuery via the batch upload service."""

    def __init__(self, clothing_item_service: ClothingItemService) -> None:
        self._clothing_item_service = clothing_item_service

    def handle(self, query: GetBatchUploadQuery) -> BatchJob:
        """Return one batch job owned by the user."""
        service = BatchUploadService(self._clothing_item_service)
        return service.get(query.user, query.job_id)
