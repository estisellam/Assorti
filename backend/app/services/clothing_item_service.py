"""Clothing item business logic (event-sourced writes, projected reads)."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.ai.garment_analysis.analyzer import GarmentAnalyzer, load_item_image_bytes
from app.ai.gateway.exceptions import LLMCancelledError
from app.ai.schemas.garment_metadata import (
    GarmentFashionMetadata,
    diff_prediction_fields,
    prediction_correction_diff,
    resolve_label_source,
    snapshot_prediction,
)
from app.core.exceptions import (
    CategoryNotFoundError,
    ClothingItemNotFoundError,
    InvalidGarmentMetadataError,
    InvalidImageTypeError,
    ImageTooLargeError,
)
from app.events.clothing_aggregate import ClothingItemAggregate
from app.events.projections import ClothingItemProjection
from app.events.aggregate import DomainEvent
from app.events.exceptions import AggregateNotFoundError, ConcurrencyConflictError
from app.events.types import AggregateType, EventType
from app.models.clothing_item import ClothingItem
from app.models.user import User
from app.repositories.category_repository import CategoryRepository
from app.repositories.clothing_item_repository import ClothingItemFilters, ClothingItemRepository
from app.schemas.clothing_item import (
    ClothingItemCreate,
    ClothingItemListResponse,
    ClothingItemResponse,
    ClothingItemSort,
    ClothingItemUpdate,
    GarmentFashionMetadataUpdate,
    ImageCrop,
)
from app.services.event_store_service import EventStoreService
from app.utils.clothing_item_image_storage import (
    delete_clothing_item_image,
    require_owned_image_reference,
    validate_image_upload,
)
from app.ai.styling.image_processor import (
    hamming_distance,
    normalize_garment_images,
    save_image_variants,
)
from app.ai.styling.garment_vocab import (
    UNCLASSIFIED_SLUG,
    category_slug_for,
    canonicalize_edit_tokens,
    display_name_en,
    is_placeholder_item_name,
    pattern_detail_allowed,
    subtype_allowed,
)
from app.services.garment_analysis_queue import (
    GarmentAnalysisQueue,
    analysis_cancelled,
    get_garment_analysis_queue,
)

logger = logging.getLogger(__name__)


class ClothingItemService:
    """Service for clothing item CRUD and query operations."""

    def __init__(
        self,
        clothing_item_repository: ClothingItemRepository,
        category_repository: CategoryRepository,
        garment_analyzer: GarmentAnalyzer | None = None,
        event_store: EventStoreService | None = None,
        analysis_queue: GarmentAnalysisQueue | None = None,
    ) -> None:
        self._clothing_item_repository = clothing_item_repository
        self._category_repository = category_repository
        self._garment_analyzer = garment_analyzer
        self._event_store = event_store
        self._analysis_queue = analysis_queue

    def list_items(
        self,
        user: User,
        filters: ClothingItemFilters,
        sort: ClothingItemSort,
    ) -> ClothingItemListResponse:
        """Return the authenticated user's clothing items from the read model."""
        items = self._clothing_item_repository.list_by_user(user.id, filters, sort)
        total = self._clothing_item_repository.count_by_user(user.id, filters)
        return ClothingItemListResponse(
            items=[self._to_response(item) for item in items],
            total=total,
        )

    def get_item(self, user: User, item_id: UUID) -> ClothingItemResponse:
        """Return a single clothing item owned by the user."""
        item = self._get_owned_item(user.id, item_id)
        return self._to_response(item)

    def create_item(self, user: User, payload: ClothingItemCreate) -> ClothingItemResponse:
        """Create a clothing item by appending ClothingCreated and projecting."""
        require_owned_image_reference(payload.image_path, user_id=user.id)
        self._ensure_category_exists(payload.category_id, user.id)
        self._require_event_store()
        aggregate = ClothingItemAggregate.create(
            user_id=user.id,
            data=self._create_payload_to_dict(payload),
        )
        self._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.CLOTHING_ITEM,
            user_id=user.id,
        )
        return self.get_item(user, aggregate.aggregate_id)

    def update_item(
        self,
        user: User,
        item_id: UUID,
        payload: ClothingItemUpdate,
    ) -> ClothingItemResponse:
        """Update a clothing item via ClothingUpdated / ClothingFavorited events."""
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return self.get_item(user, item_id)

        if "image_path" in updates:
            require_owned_image_reference(updates["image_path"], user_id=user.id)
        if payload.fashion_metadata is not None:
            self._validate_image_variants(user.id, payload.fashion_metadata)
        category_id = updates.get("category_id")
        if category_id is not None:
            self._ensure_category_exists(category_id, user.id)

        self._require_event_store()
        aggregate = self._load_or_bootstrap_aggregate(user.id, item_id)
        if aggregate.deleted or aggregate.user_id != user.id:
            raise ClothingItemNotFoundError()
        aggregate.update(updates)
        self._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.CLOTHING_ITEM,
            user_id=user.id,
        )
        return self.get_item(user, item_id)

    def delete_item(self, user: User, item_id: UUID) -> None:
        """Delete a clothing item by appending ClothingDeleted."""
        self._require_event_store()
        get_garment_analysis_queue().cancel(f"clothing-analysis:{item_id}")
        item = self._get_owned_item(user.id, item_id)
        image_path = item.image_path
        aggregate = self._load_or_bootstrap_aggregate(user.id, item_id)
        already_deleted = aggregate.deleted
        aggregate.delete()
        if aggregate.pending_events:
            self._event_store.save_aggregate(
                aggregate,
                aggregate_type=AggregateType.CLOTHING_ITEM,
                user_id=user.id,
            )
        elif already_deleted:
            ClothingItemProjection(self._clothing_item_repository._session).remove_item(item_id)
            self._clothing_item_repository._session.commit()
        try:
            delete_clothing_item_image(image_path, user_id=user.id)
            meta = item.fashion_metadata if isinstance(item.fashion_metadata, dict) else {}
            variants = meta.get("image_variants") if isinstance(meta, dict) else None
            if isinstance(variants, dict):
                for path in variants.values():
                    if isinstance(path, str):
                        delete_clothing_item_image(path, user_id=user.id)
        except OSError:
            logger.warning(
                "Failed to delete clothing item image after event-sourced delete.",
                exc_info=True,
            )

    def upload_image(
        self,
        user: User,
        item_id: UUID,
        filename: str | None,
        content_type: str | None,
        content: bytes,
    ) -> ClothingItemResponse:
        """Upload or replace the image for a clothing item owned by the user."""
        total_started = time.perf_counter()
        timing: dict[str, object] = {}
        item = self._get_owned_item(user.id, item_id)
        if item.image_path and item.analysis_status in {"queued", "analyzing"}:
            logger.info(
                "garment_analysis_upload_duplicate item_id=%s status=%s",
                item_id,
                item.analysis_status,
            )
            return self._to_response(item)
        try:
            validate_image_upload(filename, content_type, len(content))
        except (InvalidImageTypeError, ImageTooLargeError) as exc:
            logger.warning("clothing_image_upload_validation_failed reason=%s", exc.code)
            raise
        images = normalize_garment_images(
            content, filename=filename, content_type=content_type, timing=timing
        )
        stem = str(uuid4())
        storage_started = time.perf_counter()
        variants = save_image_variants(user.id, stem, images)
        timing["variant_storage_ms"] = int((time.perf_counter() - storage_started) * 1000)
        new_image_path = variants["display"]
        previous_image_path = item.image_path

        try:
            pending_category_id = None
            if images.vision_ready and is_placeholder_item_name(item.name):
                pending_category_id = self._category_id_for_slug(user.id, UNCLASSIFIED_SLUG)
            self.update_item(
                user,
                item_id,
                ClothingItemUpdate(
                    image_path=new_image_path,
                    image_crop=None,
                    **({"analysis_status": "queued"} if images.vision_ready else {}),
                    **({"category_id": pending_category_id} if pending_category_id else {}),
                ),
            )
        except Exception:
            for path in variants.values():
                delete_clothing_item_image(path, user_id=user.id)
            raise

        delete_clothing_item_image(previous_image_path, user_id=user.id)
        updated = self._get_owned_item(user.id, item_id)
        if not images.vision_ready:
            self._store_image_decode_failure(user, updated, variants, images.detected_format)
            result = self.get_item(user, item_id)
            timing["total_image_request_ms"] = int((time.perf_counter() - total_started) * 1000)
            self._log_vision_upload_timing(item_id, timing, vision_ready=False)
            return result

        user_id_value = user.id
        item_id_value = item_id
        image_bytes_value = bytes(images.vision)
        variants_value = dict(variants)
        perceptual_hash_value = images.perceptual_hash
        detected_format_value = images.detected_format

        if self._analysis_queue is not None:
            from app.services.clothing_analysis_jobs import run_clothing_analysis_job

            job_key = f"clothing-analysis:{item_id_value}"
            queued = self._analysis_queue.enqueue(
                job_key,
                lambda queue_wait_ms: run_clothing_analysis_job(
                    user_id=user_id_value,
                    item_id=item_id_value,
                    image_bytes=image_bytes_value,
                    variants=variants_value,
                    perceptual_hash=perceptual_hash_value,
                    detected_format=detected_format_value,
                    queue_wait_ms=queue_wait_ms,
                ),
            )
            if not queued:
                is_duplicate = bool(getattr(self._analysis_queue, "is_known", lambda _key: True)(job_key))
                if is_duplicate:
                    logger.info("garment_analysis_job_duplicate item_id=%s status=queued_or_running", item_id)
                else:
                    logger.warning("garment_analysis_job_rejected item_id=%s reason=queue_full", item_id)
                    self._mark_analysis_failed(
                        user_id=user_id_value,
                        item_id=item_id_value,
                        variants=variants_value,
                        detected_format=detected_format_value,
                    )
        else:
            # Unit-test/backward-compatible path when no queue is configured.
            self.process_queued_image_analysis(
                user_id=user_id_value,
                item_id=item_id_value,
                image_bytes=image_bytes_value,
                variants=variants_value,
                perceptual_hash=perceptual_hash_value,
                detected_format=detected_format_value,
                queue_wait_ms=0,
            )
        result = self.get_item(user, item_id)
        timing["total_image_request_ms"] = int((time.perf_counter() - total_started) * 1000)
        self._log_vision_upload_timing(item_id, timing, vision_ready=True)
        return result

    def remove_image(self, user: User, item_id: UUID) -> ClothingItemResponse:
        """Remove the image for a clothing item; the item itself is kept."""
        item = self._get_owned_item(user.id, item_id)
        image_path = item.image_path
        meta = item.fashion_metadata if isinstance(item.fashion_metadata, dict) else {}
        variants = meta.get("image_variants") if isinstance(meta, dict) else None

        self.update_item(
            user,
            item_id,
            ClothingItemUpdate(image_path=None, image_crop=None),
        )

        try:
            delete_clothing_item_image(image_path, user_id=user.id)
            if isinstance(variants, dict):
                for path in variants.values():
                    if isinstance(path, str):
                        delete_clothing_item_image(path, user_id=user.id)
        except OSError:
            logger.warning(
                "Failed to delete clothing item image files after removal.",
                exc_info=True,
            )
        return self.get_item(user, item_id)

    def update_image_crop(
        self, user: User, item_id: UUID, crop: ImageCrop | None
    ) -> ClothingItemResponse:
        """Set or clear the non-destructive crop rectangle for an item's image."""
        item = self._get_owned_item(user.id, item_id)
        if not item.image_path:
            raise InvalidGarmentMetadataError("Cannot adjust a crop without an image.")
        return self.update_item(user, item_id, ClothingItemUpdate(image_crop=crop))

    def process_queued_image_analysis(
        self,
        *,
        user_id: UUID,
        item_id: UUID,
        image_bytes: bytes,
        variants: dict[str, str],
        perceptual_hash: str | None,
        detected_format: str,
        queue_wait_ms: int,
    ) -> ClothingItemResponse:
        """Process one queued garment image analysis job."""
        analysis_started = time.perf_counter()
        item = self._get_owned_item(user_id, item_id)
        if item.analysis_status == "confirmed":
            logger.info(
                "garment_analysis_job_skipped item_id=%s status=confirmed queue_wait_ms=%d",
                item_id,
                queue_wait_ms,
            )
            return self._to_response(item)
        if item.analysis_status not in {"queued", "failed", "pending", "analyzing"}:
            logger.info(
                "garment_analysis_job_skipped item_id=%s status=%s queue_wait_ms=%d",
                item_id,
                item.analysis_status,
                queue_wait_ms,
            )
            return self._to_response(item)

        aggregate = self._load_or_bootstrap_aggregate(user_id, item_id)
        analysis_version = self._save_analysis_update(
            user_id=user_id, item_id=item_id, updates={"analysis_status": "analyzing"},
            expected_version=aggregate.version,
        )
        if analysis_version is None:
            return self.get_item_by_user_id(user_id, item_id)
        item = self._get_owned_item(user_id, item_id)
        try:
            analyzed, written_version = self._analyze_and_store(
                user_id, item, image_bytes=image_bytes, expect_vision=True,
                expected_version=analysis_version,
            )
        except (LLMCancelledError, ClothingItemNotFoundError):
            logger.info("garment_analysis_job_stopped item_id=%s reason=deleted", item_id)
            raise
        except Exception:
            logger.warning("garment_analysis_job_failed")
            self._mark_analysis_failed(
                user_id=user_id, item_id=item_id, variants=variants,
                detected_format=detected_format, expected_version=analysis_version,
            )
            return self.get_item_by_user_id(user_id, item_id)
        if written_version is None:
            return analyzed

        provenance_storage_started = time.perf_counter()
        metadata = analyzed.fashion_metadata
        extra: dict[str, object] = {}
        category_id = None
        if metadata is not None:
            extra["image_variants"] = variants
            extra["perceptual_hash"] = perceptual_hash
            extra["possible_duplicate_item_id"] = self._find_duplicate(
                user_id, perceptual_hash, exclude=item_id
            )
            extra["display_name"] = display_name_en(
                engine_bucket=metadata.engine_bucket,
                subtype=metadata.subcategory,
                color=metadata.primary_color,
                material=metadata.material,
                length=metadata.length,
                color_detail=metadata.color_detail,
                pattern=metadata.pattern,
                pattern_detail=metadata.pattern_detail,
            )
            metadata = metadata.model_copy(update=extra)
            category_id = self._category_id_for_bucket(
                user_id, metadata.engine_bucket, metadata.subcategory
            )
            scene = metadata.scene_type
            status = analyzed.analysis_status
            if scene in {"multiple_garments", "worn_outfit"}:
                status = "scene_review"
            name_update = extra["display_name"] if isinstance(extra["display_name"], str) else None
            self._require_event_store()
            payload: dict[str, object] = {
                "fashion_metadata": metadata.model_dump(mode="json"),
                "analysis_status": status,
            }
            if category_id is not None:
                payload["category_id"] = category_id
            if name_update and analyzed.name in {"פריט חדש", "New item", "item"}:
                payload["name"] = name_update
            self._save_analysis_update(
                user_id=user_id, item_id=item_id, updates=payload,
                expected_version=written_version,
            )
        provenance_storage_ms = int((time.perf_counter() - provenance_storage_started) * 1000)
        result = self.get_item_by_user_id(user_id, item_id)
        logger.info(
            "garment_analysis_job_finished item_id=%s queue_wait_ms=%d analysis_ms=%d "
            "provenance_storage_ms=%d status=%s",
            item_id,
            queue_wait_ms,
            int((time.perf_counter() - analysis_started) * 1000),
            provenance_storage_ms,
            result.analysis_status,
        )
        return result

    @staticmethod
    def _log_vision_upload_timing(
        item_id: UUID,
        timing: dict[str, object],
        *,
        vision_ready: bool,
    ) -> None:
        logger.info(
            "garment_vision_upload_timing item_id=%s vision_ready=%s "
            "original=%sx%s original_bytes=%s detected_format=%s "
            "vision=%sx%s vision_jpeg_bytes=%s preprocess_ms=%s "
            "ollama_image_bytes=%s ollama_base64_chars=%s prompt_chars=%s request_build_ms=%s "
            "ollama_wall_ms=%s ollama_load_ms=%s ollama_prompt_eval_ms=%s ollama_eval_ms=%s "
            "ollama_total_ms=%s prompt_eval_count=%s eval_count=%s "
            "response_parse_ms=%s normalization_ms=%s variant_storage_ms=%s "
            "provenance_storage_ms=%s total_image_request_ms=%s",
            item_id,
            str(vision_ready).lower(),
            timing.get("original_width"),
            timing.get("original_height"),
            timing.get("original_bytes"),
            timing.get("detected_format"),
            timing.get("vision_width"),
            timing.get("vision_height"),
            timing.get("vision_jpeg_bytes"),
            timing.get("preprocess_ms"),
            timing.get("ollama_image_bytes"),
            timing.get("ollama_image_base64_chars"),
            timing.get("ollama_prompt_chars"),
            timing.get("ollama_request_build_ms"),
            timing.get("ollama_wall_ms"),
            timing.get("ollama_load_ms"),
            timing.get("ollama_prompt_eval_ms"),
            timing.get("ollama_eval_ms"),
            timing.get("ollama_total_ms"),
            timing.get("ollama_prompt_eval_count"),
            timing.get("ollama_eval_count"),
            timing.get("response_parse_ms"),
            timing.get("normalization_ms"),
            timing.get("variant_storage_ms"),
            timing.get("provenance_storage_ms"),
            timing.get("total_image_request_ms"),
        )

    def _find_duplicate(self, user_id: UUID, phash: str | None, *, exclude: UUID) -> str | None:
        if not phash:
            return None
        items = self._clothing_item_repository.list_by_user(
            user_id, ClothingItemFilters(), ClothingItemSort.NEWEST
        )
        for other in items:
            if other.id == exclude:
                continue
            meta = other.fashion_metadata if isinstance(other.fashion_metadata, dict) else {}
            other_hash = meta.get("perceptual_hash")
            if isinstance(other_hash, str) and hamming_distance(phash, other_hash) <= 8:
                return str(other.id)
        return None

    def get_item_by_user_id(self, user_id: UUID, item_id: UUID) -> ClothingItemResponse:
        """Return an item when only the authenticated user id is needed."""
        return self._to_response(self._get_owned_item(user_id, item_id))

    def _update_item_fields(
        self,
        *,
        user_id: UUID,
        item_id: UUID,
        updates: dict[str, object],
    ) -> None:
        self._require_event_store()
        aggregate = self._load_or_bootstrap_aggregate(user_id, item_id)
        aggregate.update(updates)
        self._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.CLOTHING_ITEM,
            user_id=user_id,
        )

    def _save_analysis_update(
        self, *, user_id: UUID, item_id: UUID, updates: dict[str, object],
        expected_version: int, allow_confirmed: bool = False,
    ) -> int | None:
        """CAS against the captured event version; never retry stale AI over a human edit."""
        aggregate = self._load_or_bootstrap_aggregate(user_id, item_id)
        if (aggregate.user_id != user_id or aggregate.deleted
                or (aggregate.analysis_status == "confirmed" and not allow_confirmed)
                ):
            logger.info("garment_analysis_result_discarded reason=stale_or_confirmed")
            self._clothing_item_repository._session.expire_all()
            return None
        if aggregate.version != expected_version:
            events = self._event_store.list_for_aggregate(
                aggregate_type=AggregateType.CLOTHING_ITEM, aggregate_id=item_id,
            )
            newer = [event for event in events if event.version > expected_version]
            # Unrelated edits (e.g. favoriting) must not strand an active analysis.
            # Any metadata/status/image change invalidates the old model result.
            editable = {"name", "color", "brand", "size", "notes", "season", "occasion", "is_favorite"}
            changed = set()
            for event in newer:
                fields = set((event.payload or {}).get("fields", []))
                if event.event_type == EventType.CLOTHING_FAVORITED:
                    fields = {"is_favorite"}
                elif event.event_type != EventType.CLOTHING_UPDATED or not fields <= editable:
                    break
                changed.update(fields)
            else:
                if newer:
                    updates = {key: value for key, value in updates.items() if key not in changed}
                    aggregate.update(updates)
                    return self._commit_analysis_aggregate(aggregate, user_id)

            logger.info("garment_analysis_result_discarded reason=stale_or_confirmed")
            self._clothing_item_repository._session.expire_all()
            return None
        aggregate.update(updates)
        return self._commit_analysis_aggregate(aggregate, user_id)

    def _commit_analysis_aggregate(self, aggregate: ClothingItemAggregate, user_id: UUID) -> int | None:
        try:
            self._event_store.save_aggregate(
                aggregate, aggregate_type=AggregateType.CLOTHING_ITEM, user_id=user_id,
            )
        except ConcurrencyConflictError:
            self._clothing_item_repository._session.rollback()
            logger.info("garment_analysis_result_discarded reason=concurrent_write")
            return None
        return aggregate.version

    def _mark_analysis_failed(
        self,
        *,
        user_id: UUID,
        item_id: UUID,
        variants: dict[str, str],
        detected_format: str,
        expected_version: int | None = None,
    ) -> None:
        item = self._get_owned_item(user_id, item_id)
        aggregate = self._load_or_bootstrap_aggregate(user_id, item_id)
        if aggregate.analysis_status not in {"queued", "analyzing", "failed", "pending"}:
            return
        if expected_version is None:
            expected_version = aggregate.version
        existing_meta = item.fashion_metadata if isinstance(item.fashion_metadata, dict) else {}
        merged_variants = variants or (
            existing_meta.get("image_variants") if isinstance(existing_meta.get("image_variants"), dict) else {}
        )
        metadata = GarmentFashionMetadata(
            analyzed_at=datetime.now(timezone.utc).isoformat(),
            analysis_model="unavailable",
            image_variants=merged_variants if isinstance(merged_variants, dict) else {},
        )
        logger.info(
            "[garment-image] analysis_failed item_id=%s detected_format=%s",
            item_id,
            detected_format,
        )
        self._save_analysis_update(
            user_id=user_id,
            item_id=item_id,
            expected_version=expected_version,
            updates={
                "fashion_metadata": metadata.model_dump(mode="json"),
                "analysis_status": "failed",
            },
        )

    def update_fashion_metadata(
        self,
        user: User,
        item_id: UUID,
        payload: GarmentFashionMetadataUpdate,
    ) -> ClothingItemResponse:
        """Save user-reviewed fashion metadata for a clothing item."""
        item = self._get_owned_item(user.id, item_id)
        self._require_event_store()
        existing = item.fashion_metadata if isinstance(item.fashion_metadata, dict) else {}
        raw = payload.fashion_metadata
        self._validate_image_variants(user.id, raw)
        if raw.engine_bucket and raw.subcategory and not subtype_allowed(raw.engine_bucket, raw.subcategory):
            raise InvalidGarmentMetadataError("subtype is not valid for the selected category")
        if raw.pattern_detail and not pattern_detail_allowed(raw.pattern, raw.pattern_detail):
            raise InvalidGarmentMetadataError("pattern_detail requires an animal pattern")
        metadata = GarmentFashionMetadata.model_validate(canonicalize_edit_tokens(raw.model_dump()))
        display = metadata.display_name if metadata.display_name and not any("\u0590" <= char <= "\u05ff" for char in metadata.display_name) else display_name_en(
            engine_bucket=metadata.engine_bucket,
            subtype=metadata.subcategory,
            color=metadata.primary_color,
            material=metadata.material,
            length=metadata.length,
            color_detail=metadata.color_detail,
            pattern=metadata.pattern,
            pattern_detail=metadata.pattern_detail,
        )
        initial = metadata.initial_prediction or existing.get("initial_prediction")
        if not isinstance(initial, dict):
            initial = None
        corrected_fields = diff_prediction_fields(initial, metadata)
        correction_diff = prediction_correction_diff(initial, metadata)
        user_corrected = bool(corrected_fields)
        label_source = resolve_label_source(
            initial=initial if isinstance(initial, dict) else None,
            vision_raw=existing.get("vision_raw") or metadata.vision_raw,
            analysis_model=metadata.analysis_model or existing.get("analysis_model"),
            user_corrected=user_corrected,
        )
        metadata = metadata.model_copy(
            update={
                "display_name": display,
                "vision_raw": existing.get("vision_raw") or metadata.vision_raw,
                "analysis_model": metadata.analysis_model or existing.get("analysis_model"),
                "analysis_provider": metadata.analysis_provider or existing.get("analysis_provider"),
                "vision_prompt_version": metadata.vision_prompt_version
                or existing.get("vision_prompt_version"),
                "analyzed_at": metadata.analyzed_at or existing.get("analyzed_at"),
                "initial_prediction": initial,
                "corrected_fields": corrected_fields,
                "correction_diff": correction_diff,
                "confirmed_at": datetime.now(timezone.utc).isoformat(),
                "user_corrected": user_corrected,
                "label_source": label_source,
                "prior_confirmed": existing.get("prior_confirmed") or metadata.prior_confirmed,
            }
        )
        updates: dict[str, object] = {
            "fashion_metadata": metadata.model_dump(mode="json"),
            "analysis_status": "confirmed",
            "name": display,
        }
        mapped_category = self._category_id_for_bucket(
            user.id, metadata.engine_bucket, metadata.subcategory
        )
        if mapped_category:
            updates["category_id"] = mapped_category
        if metadata.primary_color:
            updates["color"] = metadata.primary_color
        for attempt in range(3):
            aggregate = self._load_or_bootstrap_aggregate(user.id, item_id)
            if aggregate.user_id != user.id or aggregate.deleted:
                raise ClothingItemNotFoundError()
            aggregate.update(updates)
            try:
                self._event_store.save_aggregate(
                    aggregate, aggregate_type=AggregateType.CLOTHING_ITEM, user_id=user.id,
                )
                break
            except ConcurrencyConflictError:
                self._clothing_item_repository._session.rollback()
                if attempt == 2:
                    raise
        return self.get_item(user, item_id)

    def reanalyze_item(self, user: User, item_id: UUID) -> ClothingItemResponse:
        """Re-run garment analysis for an existing clothing item."""
        item = self._get_owned_item(user.id, item_id)
        start_version = self._load_or_bootstrap_aggregate(user.id, item_id).version
        image_bytes = load_item_image_bytes(item.image_path, user_id=user.id)
        orig_bytes = None
        if isinstance(item.fashion_metadata, dict):
            variants = item.fashion_metadata.get("image_variants") or {}
            orig = variants.get("original") if isinstance(variants, dict) else None
            if isinstance(orig, str):
                orig_bytes = load_item_image_bytes(orig, user_id=user.id)
        candidate = orig_bytes or image_bytes
        if candidate:
            images = normalize_garment_images(
                candidate, filename=item.image_path, remove_background=False,
            )
            if not images.vision_ready and orig_bytes and orig_bytes is not candidate:
                images = normalize_garment_images(
                    orig_bytes, filename="original", remove_background=False,
                )
            if not images.vision_ready:
                self._store_image_decode_failure(user, item, {}, images.detected_format)
                return self.get_item(user, item_id)
            variants = {}
            if isinstance(item.fashion_metadata, dict):
                raw_variants = item.fashion_metadata.get("image_variants")
                if isinstance(raw_variants, dict):
                    variants = {str(key): str(value) for key, value in raw_variants.items()}
            user_id_value = user.id
            item_id_value = item_id
            image_bytes_value = bytes(images.vision)
            variants_value = dict(variants)
            perceptual_hash_value = images.perceptual_hash
            detected_format_value = images.detected_format
            queued_version = self._save_analysis_update(
                user_id=user_id_value, item_id=item_id_value,
                updates={"analysis_status": "queued"}, expected_version=start_version,
                allow_confirmed=True,  # explicit reanalysis may replace the old confirmation, never a newer one
            )
            if queued_version is None:
                return self.get_item(user, item_id)
            if self._analysis_queue is not None:
                from app.services.clothing_analysis_jobs import run_clothing_analysis_job

                job_key = f"clothing-analysis:{item_id_value}"
                queued = self._analysis_queue.enqueue(
                    job_key,
                    lambda queue_wait_ms: run_clothing_analysis_job(
                        user_id=user_id_value,
                        item_id=item_id_value,
                        image_bytes=image_bytes_value,
                        variants=variants_value,
                        perceptual_hash=perceptual_hash_value,
                        detected_format=detected_format_value,
                        queue_wait_ms=queue_wait_ms,
                    ),
                )
                if not queued and not bool(getattr(self._analysis_queue, "is_known", lambda _key: True)(job_key)):
                    logger.warning("garment_analysis_job_rejected item_id=%s reason=queue_full", item_id)
                    self._mark_analysis_failed(
                        user_id=user_id_value,
                        item_id=item_id_value,
                        variants=variants_value,
                        detected_format=detected_format_value,
                    )
                return self.get_item(user, item_id)
            return self.process_queued_image_analysis(
                user_id=user_id_value,
                item_id=item_id_value,
                image_bytes=image_bytes_value,
                variants=variants_value,
                perceptual_hash=perceptual_hash_value,
                detected_format=detected_format_value,
                queue_wait_ms=0,
            )
        response, _ = self._analyze_and_store(
            user, item, image_bytes=None, expect_vision=False,
        )
        return response

    def _store_image_decode_failure(
        self,
        user: User,
        item: ClothingItem,
        variants: dict[str, str],
        detected_format: str,
    ) -> None:
        existing_meta = item.fashion_metadata if isinstance(item.fashion_metadata, dict) else {}
        merged_variants = variants or (
            existing_meta.get("image_variants") if isinstance(existing_meta.get("image_variants"), dict) else {}
        )
        metadata = GarmentFashionMetadata(
            analyzed_at=datetime.now(timezone.utc).isoformat(),
            analysis_model="image_decode_failed",
            image_variants=merged_variants if isinstance(merged_variants, dict) else {},
        )
        self._require_event_store()
        aggregate = self._load_or_bootstrap_aggregate(user.id, item.id)
        payload: dict[str, object] = {
            "fashion_metadata": metadata.model_dump(mode="json"),
            "analysis_status": "failed",
        }
        logger.info(
            "[garment-image] decode_failed item_id=%s detected_format=%s",
            item.id,
            detected_format,
        )
        aggregate.update(payload)
        self._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.CLOTHING_ITEM,
            user_id=user.id,
        )

    def _analyze_and_store(
        self,
        user: User | UUID,
        item: ClothingItem,
        *,
        image_bytes: bytes | None,
        expect_vision: bool = False,
        timing: dict[str, object] | None = None,
        expected_version: int | None = None,
    ) -> tuple[ClothingItemResponse, int | None]:
        """Analyze garment metadata once and persist via ClothingUpdated."""
        if self._garment_analyzer is None:
            return self._to_response(item), None
        user_id = user.id if isinstance(user, User) else user

        if expected_version is None:
            expected_version = self._load_or_bootstrap_aggregate(user_id, item.id).version
        try:
            metadata = self._garment_analyzer.analyze_item(
                item, image_bytes=image_bytes, timing=timing
            )
        except Exception as exc:
            from app.core.validation_diagnostics import model_validation_diagnostics
            from pydantic import ValidationError
            if isinstance(exc, (LLMCancelledError, ClothingItemNotFoundError)) or analysis_cancelled():
                raise
            diagnostics = (model_validation_diagnostics(exc, GarmentFashionMetadata)
                           if isinstance(exc, ValidationError)
                           else {"category": "garment_analysis_failure", "failure_type": type(exc).__name__})
            logger.warning(
                "garment_analysis_failed item_id=%s expect_vision=%s diagnostics=%s",
                item.id,
                expect_vision,
                diagnostics,
            )
            metadata = GarmentFashionMetadata(
                analyzed_at=datetime.now(timezone.utc).isoformat(),
                analysis_model="unavailable",
            )
            used_vision = False
            status = "pending_review" if not expect_vision else "failed"
            version = self._save_analysis_update(
                user_id=user_id, item_id=item.id, expected_version=expected_version,
                updates={"fashion_metadata": metadata.model_dump(mode="json"), "analysis_status": status},
            )
            return self.get_item_by_user_id(user_id, item.id), version

        if analysis_cancelled():
            raise LLMCancelledError()
        used_vision = (metadata.analysis_model or "") not in {"legacy_fields", ""}
        scene = metadata.scene_type
        if scene in {"multiple_garments", "worn_outfit"}:
            status = "scene_review"
        elif used_vision:
            status = "pending_review"
        elif expect_vision:
            status = "failed"
        else:
            status = "pending_review"
        prior_confirmed = None
        existing_meta = item.fashion_metadata if isinstance(item.fashion_metadata, dict) else {}
        if item.analysis_status == "confirmed" and existing_meta:
            prior_confirmed = {
                "confirmed": snapshot_prediction(GarmentFashionMetadata.model_validate(existing_meta)),
                "confirmed_at": existing_meta.get("confirmed_at"),
                "user_corrected": existing_meta.get("user_corrected"),
                "vision_raw": existing_meta.get("vision_raw"),
                "initial_prediction": existing_meta.get("initial_prediction"),
            }
            metadata = metadata.model_copy(update={"prior_confirmed": prior_confirmed})
        self._require_event_store()
        updates: dict[str, object] = {
            "fashion_metadata": metadata.model_dump(mode="json"),
            "analysis_status": status,
        }
        if metadata.primary_color and not item.color:
            updates["color"] = metadata.primary_color
        if metadata.category and item.name in {"פריט חדש", "New item", "item"}:
            updates["name"] = metadata.category
        version = self._save_analysis_update(
            user_id=user_id, item_id=item.id, updates=updates, expected_version=expected_version,
        )
        return self.get_item_by_user_id(user_id, item.id), version

    def _load_or_bootstrap_aggregate(
        self,
        user_id: UUID,
        item_id: UUID,
    ) -> ClothingItemAggregate:
        assert self._event_store is not None
        try:
            return self._event_store.load_clothing_aggregate(item_id)
        except AggregateNotFoundError:
            item = self._get_owned_item(user_id, item_id)
            aggregate = ClothingItemAggregate(aggregate_id=item.id)
            aggregate._raise(  # noqa: SLF001 — bootstrap legacy row into the event stream
                DomainEvent(
                    event_type=EventType.CLOTHING_CREATED,
                    payload={
                        "id": str(item.id),
                        "user_id": str(item.user_id),
                        "category_id": str(item.category_id),
                        "name": item.name,
                        "color": item.color,
                        "brand": item.brand,
                        "size": item.size,
                        "season": item.season,
                        "occasion": item.occasion,
                        "image_path": item.image_path,
                        "notes": item.notes,
                        "is_favorite": item.is_favorite,
                        "fashion_metadata": item.fashion_metadata,
                        "analysis_status": item.analysis_status,
                    },
                    metadata={"bootstrap": True},
                )
            )
            self._event_store.save_aggregate(
                aggregate,
                aggregate_type=AggregateType.CLOTHING_ITEM,
                user_id=user_id,
                metadata={"bootstrap": True},
            )
            return self._event_store.load_clothing_aggregate(item_id)

    def _category_id_for_bucket(
        self, user_id: UUID, bucket: str | None, subtype: str | None = None
    ) -> UUID | None:
        slug = category_slug_for(bucket, subtype)
        if not slug:
            return None
        return self._category_id_for_slug(user_id, slug)

    def _category_id_for_slug(self, user_id: UUID, slug: str) -> UUID | None:
        for category in self._category_repository.list_accessible_by_user(user_id):
            if category.slug == slug:
                return category.id
        return None

    def _get_owned_item(self, user_id: UUID, item_id: UUID) -> ClothingItem:
        item = self._clothing_item_repository.get_by_id_and_user(item_id, user_id)
        if item is None:
            raise ClothingItemNotFoundError()
        return item

    @staticmethod
    def _validate_image_variants(user_id: UUID, metadata: GarmentFashionMetadata) -> None:
        for path in metadata.image_variants.values():
            require_owned_image_reference(path, user_id=user_id)

    def _ensure_category_exists(self, category_id: UUID, user_id: UUID) -> None:
        if self._category_repository.get_accessible_by_id(category_id, user_id) is None:
            raise CategoryNotFoundError()

    def _require_event_store(self) -> None:
        if self._event_store is None:
            raise RuntimeError("Event store is required for clothing write operations.")

    @staticmethod
    def _create_payload_to_dict(payload: ClothingItemCreate) -> dict[str, object]:
        return {
            "name": payload.name.strip(),
            "category_id": payload.category_id,
            "color": payload.color,
            "brand": payload.brand,
            "size": payload.size,
            "season": payload.season,
            "occasion": payload.occasion,
            "image_path": payload.image_path,
            "notes": payload.notes,
            "is_favorite": payload.is_favorite,
        }

    @staticmethod
    def _to_response(item: ClothingItem) -> ClothingItemResponse:
        fashion_metadata = None
        if isinstance(item.fashion_metadata, dict):
            fashion_metadata = GarmentFashionMetadata.model_validate(item.fashion_metadata)
        if fashion_metadata is not None:
            analysis_ran = (fashion_metadata.analysis_model or "") not in {"legacy_fields", "", None}
        else:
            analysis_ran = False
        failed = item.analysis_status == "failed"
        review_needed = item.analysis_status in {
            "pending",
            "pending_review",
            "scene_review",
            "failed",
        }
        return ClothingItemResponse(
            id=item.id,
            name=item.name,
            category_id=item.category_id,
            category_name=item.category.name if item.category is not None else "",
            color=item.color,
            brand=item.brand,
            size=item.size,
            season=item.season,
            occasion=item.occasion,
            image_path=item.image_path,
            image_crop=item.image_crop,
            notes=item.notes,
            is_favorite=item.is_favorite,
            fashion_metadata=fashion_metadata,
            analysis_status=item.analysis_status,
            analysis_ran=analysis_ran and not failed,
            analysis_failed=failed,
            review_needed=review_needed,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )
