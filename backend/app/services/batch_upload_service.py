"""Run a batch photo off the request thread and save the approved items."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from uuid import UUID, uuid4

from app.ai.batch_upload.pipeline import BatchPipeline
from app.ai.batch_upload.stages import (
    FRIENDLY,
    AnalyzerTagger,
    FlatBackgroundSegmenter,
    MaskBackgroundRemover,
    OllamaGarmentDetector,
    strip_metadata,
)
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.batch_upload.types import PipelineItem
from PIL import UnidentifiedImageError

from app.config.settings import settings
from app.core.exceptions import AppError, InvalidImageTypeError
from app.models.user import User
from app.schemas.clothing_item import ClothingItemCreate, ClothingItemResponse, ClothingItemUpdate, ImageCrop
from app.services.clothing_item_service import ClothingItemService
from app.utils.clothing_item_image_storage import save_clothing_item_image, validate_image_upload

MAX_PER_HOUR = 8
_WINDOW_SECONDS = 60 * 60
_attempts: dict[UUID, list[float]] = {}
_attempts_lock = threading.Lock()
_jobs: dict[UUID, BatchJob] = {}
_jobs_lock = threading.Lock()
_pipeline: BatchPipeline | None = None


def reset_batch_rate_limit() -> None:
    with _attempts_lock:
        _attempts.clear()


@dataclass
class BatchItemRecord:
    id: str
    box: dict[str, float]
    label: str
    color: str | None
    season: str | None
    occasion: str | None
    category_hint: str | None
    tags: dict
    crop_path: str
    mask_path: str
    cleaned_path: str


@dataclass
class BatchJob:
    id: UUID
    user_id: UUID
    status: str
    message: str
    stage: str
    current: int
    total: int
    failure: str | None = None
    original_path: str | None = None
    items: list[BatchItemRecord] = field(default_factory=list)


class BatchUploadService:
    def __init__(self, clothing_items: ClothingItemService, pipeline: BatchPipeline | None = None) -> None:
        self._clothing_items = clothing_items
        self._pipeline = pipeline
        self._inline = pipeline is not None

    def start(self, user: User, filename: str | None, content_type: str | None, content: bytes) -> BatchJob:
        validate_image_upload(filename, content_type, len(content))
        _consume_rate_limit(user.id)
        try:
            cleaned = strip_metadata(content)
        except (UnidentifiedImageError, OSError):
            raise InvalidImageTypeError() from None
        job_id = uuid4()
        original_path = save_clothing_item_image(user.id, f"batch-{job_id}-original.png", cleaned)
        job = BatchJob(
            id=job_id,
            user_id=user.id,
            status="queued",
            message="Finding items…",
            stage="finding",
            current=0,
            total=0,
            original_path=original_path,
        )
        with _jobs_lock:
            _jobs[job_id] = job
        if self._inline:
            self._run(user.id, job_id, cleaned)
        else:
            threading.Thread(
                target=self._run,
                args=(user.id, job_id, cleaned),
                name=f"batch-upload-{job_id}",
                daemon=True,
            ).start()
        return self.get(user, job_id)

    def get(self, user: User, job_id: UUID) -> BatchJob:
        job = _jobs.get(job_id)
        if job is None or job.user_id != user.id:
            raise AppError("BATCH_NOT_FOUND", "That upload could not be found.", 404)
        return job

    def save(self, user: User, job_id: UUID, selections: list[dict]) -> list[ClothingItemResponse]:
        job = self.get(user, job_id)
        if job.status != "ready":
            raise AppError("BATCH_NOT_READY", "Those items are not ready to save yet.", 409)
        by_id = {item.id: item for item in job.items}
        created: list[ClothingItemResponse] = []
        for selection in selections:
            if selection.get("removed"):
                continue
            record = by_id.get(str(selection.get("id")))
            if record is None:
                continue
            name = str(selection.get("name") or record.label or "Garment").strip() or "Garment"
            category_id = selection.get("category_id")
            if category_id is None:
                raise AppError("BATCH_CATEGORY_REQUIRED", "Choose a category for each item.", 422)
            payload = ClothingItemCreate(
                name=name[:255],
                category_id=category_id,
                color=_optional(selection.get("color") or record.color),
                season=_optional(selection.get("season") or record.season),
                occasion=_optional(selection.get("occasion") or record.occasion),
                image_path=record.cleaned_path,
                notes=_optional(selection.get("notes")),
            )
            item = self._clothing_items.create_item(user, payload)
            metadata = _metadata_for(record, job.original_path)
            self._clothing_items.update_item(
                user,
                item.id,
                ClothingItemUpdate(fashion_metadata=metadata),
            )
            crop = selection.get("image_crop")
            if isinstance(crop, dict):
                self._clothing_items.update_image_crop(user, item.id, ImageCrop.model_validate(crop))
            created.append(self._clothing_items.get_item(user, item.id))
        job.status = "saved"
        return created

    def _run(self, user_id: UUID, job_id: UUID, content: bytes) -> None:
        job = _jobs[job_id]

        def progress(stage: str, current: int, total: int, message: str) -> None:
            job.stage = stage
            job.current = current
            job.total = total
            job.message = message
            job.status = "processing"

        try:
            result = self._active_pipeline().run(content, progress=progress)
        except Exception:
            job.status = "failed"
            job.failure = "detection_failed"
            job.message = FRIENDLY["detection_failed"]
            return
        if result.failure:
            job.status = "failed"
            job.failure = result.failure
            job.message = result.message or FRIENDLY.get(result.failure, FRIENDLY["detection_failed"])
            return
        job.items = [_store_item(user_id, job_id, index, item) for index, item in enumerate(result.items)]
        job.status = "ready"
        job.stage = "ready"
        job.current = len(job.items)
        job.total = len(job.items)
        job.message = f"Found {len(job.items)} items"

    def _active_pipeline(self) -> BatchPipeline:
        if self._pipeline is not None:
            return self._pipeline
        global _pipeline
        if _pipeline is None:
            _pipeline = _default_pipeline()
        return _pipeline


def _metadata_for(record: BatchItemRecord, original_path: str | None) -> GarmentFashionMetadata:
    try:
        metadata = GarmentFashionMetadata.model_validate(record.tags or {})
    except Exception:
        metadata = GarmentFashionMetadata()
    box = record.box
    metadata.image_variants = {
        **metadata.image_variants,
        "batch_source": original_path or record.cleaned_path,
        "batch_crop": record.crop_path,
        "batch_mask": record.mask_path,
        "batch_cleaned": record.cleaned_path,
        "batch_box": f"{box['x']},{box['y']},{box['width']},{box['height']}",
    }
    return metadata


def _store_item(user_id: UUID, job_id: UUID, index: int, item: PipelineItem) -> BatchItemRecord:
    stem = f"batch-{job_id}-{index}"
    tags = item.tags or {}
    label = str(tags.get("display_name") or item.box.label or "Garment").replace("_", " ")
    season = tags.get("suitable_seasons") or tags.get("seasons") or []
    occasion = tags.get("occasions") or []
    return BatchItemRecord(
        id=f"{job_id}-{index}",
        box={"x": item.box.x, "y": item.box.y, "width": item.box.width, "height": item.box.height},
        label=label[:1].upper() + label[1:] if label else "Garment",
        color=_optional(tags.get("primary_color") or tags.get("color")),
        season=_first(season),
        occasion=_first(occasion),
        category_hint=_optional(tags.get("engine_bucket") or tags.get("category")),
        tags=tags,
        crop_path=save_clothing_item_image(user_id, f"{stem}-crop.png", item.crop_png),
        mask_path=save_clothing_item_image(user_id, f"{stem}-mask.png", item.mask_png),
        cleaned_path=save_clothing_item_image(user_id, f"{stem}-cleaned.png", item.cleaned_png),
    )


def _default_pipeline() -> BatchPipeline:
    from app.ai.garment_analysis.analyzer import GarmentAnalyzer
    from app.ai.providers.factory import build_vision_provider
    from app.core.dependencies import get_ollama_gateway

    gateway = get_ollama_gateway()
    analyzer = GarmentAnalyzer(
        llm_gateway=gateway,
        vision_model=settings.ollama_vision_model or None,
        vision_provider=build_vision_provider(settings, gateway),
    )
    return BatchPipeline(
        OllamaGarmentDetector(
            base_url=settings.ollama_base_url,
            model=settings.ollama_vision_model,
            timeout_seconds=45,
        ),
        FlatBackgroundSegmenter(),
        MaskBackgroundRemover(),
        AnalyzerTagger(analyzer),
        stage_timeout_seconds=45,
    )


def _consume_rate_limit(user_id: UUID) -> None:
    now = time.monotonic()
    with _attempts_lock:
        recent = [stamp for stamp in _attempts.get(user_id, []) if now - stamp < _WINDOW_SECONDS]
        if len(recent) >= MAX_PER_HOUR:
            raise AppError(
                "BATCH_RATE_LIMITED",
                "You've added several photos recently. Try again in a little while.",
                429,
            )
        recent.append(now)
        _attempts[user_id] = recent


def _optional(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _first(value: object) -> str | None:
    if isinstance(value, list) and value:
        return _optional(value[0])
    return _optional(value)
