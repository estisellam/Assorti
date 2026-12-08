"""Batch garment upload. The photo is processed off the request thread."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field

from app.core.dependencies import (
    CurrentUser,
    get_command_dispatcher,
    get_query_dispatcher,
    require_terms_accepted,
)
from app.cqrs.commands.batch_upload import SaveBatchUploadCommand, StartBatchUploadCommand
from app.cqrs.dispatchers.command_dispatcher import CommandDispatcher
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher
from app.cqrs.queries.batch_upload import GetBatchUploadQuery
from app.schemas.clothing_item import ClothingItemResponse, ImageCrop
from app.services.batch_upload_service import BatchItemRecord, BatchJob

router = APIRouter(
    prefix="/clothing-items/batch",
    tags=["batch-upload"],
    dependencies=[Depends(require_terms_accepted)],
)


class BatchItemResponse(BaseModel):
    id: str
    label: str
    color: str | None = None
    season: str | None = None
    occasion: str | None = None
    category_hint: str | None = None
    box: dict[str, float]
    crop_path: str
    mask_path: str
    cleaned_path: str
    tags: dict


class BatchJobResponse(BaseModel):
    id: UUID
    status: str
    message: str
    stage: str
    current: int
    total: int
    failure: str | None = None
    original_path: str | None = None
    items: list[BatchItemResponse] = Field(default_factory=list)


class BatchSaveItem(BaseModel):
    id: str
    name: str | None = None
    category_id: UUID | None = None
    color: str | None = None
    season: str | None = None
    occasion: str | None = None
    notes: str | None = None
    removed: bool = False
    image_crop: ImageCrop | None = None


class BatchSaveRequest(BaseModel):
    items: list[BatchSaveItem]


def _item_response(item: BatchItemRecord) -> BatchItemResponse:
    return BatchItemResponse(
        id=item.id,
        label=item.label,
        color=item.color,
        season=item.season,
        occasion=item.occasion,
        category_hint=item.category_hint,
        box=item.box,
        crop_path=item.crop_path,
        mask_path=item.mask_path,
        cleaned_path=item.cleaned_path,
        tags=item.tags,
    )


def _job_response(job: BatchJob) -> BatchJobResponse:
    return BatchJobResponse(
        id=job.id,
        status=job.status,
        message=job.message,
        stage=job.stage,
        current=job.current,
        total=job.total,
        failure=job.failure,
        original_path=job.original_path,
        items=[_item_response(item) for item in job.items],
    )


@router.post("", response_model=BatchJobResponse, status_code=202)
async def start_batch_upload(
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
    image: Annotated[UploadFile, File()],
) -> BatchJobResponse:
    content = await image.read()
    job = command_dispatcher.execute(
        StartBatchUploadCommand(
            user=current_user,
            filename=image.filename,
            content_type=image.content_type,
            content=content,
        )
    )
    return _job_response(job)


@router.get("/{job_id}", response_model=BatchJobResponse)
def get_batch_upload(
    job_id: UUID,
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
) -> BatchJobResponse:
    job = query_dispatcher.execute(GetBatchUploadQuery(user=current_user, job_id=job_id))
    return _job_response(job)


@router.post("/{job_id}/save", response_model=list[ClothingItemResponse])
def save_batch_upload(
    job_id: UUID,
    payload: BatchSaveRequest,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> list[ClothingItemResponse]:
    return command_dispatcher.execute(
        SaveBatchUploadCommand(
            user=current_user,
            job_id=job_id,
            items=tuple(item.model_dump() for item in payload.items),
        )
    )
