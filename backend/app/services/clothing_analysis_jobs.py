"""Background clothing image analysis job runner."""

from __future__ import annotations

import logging
import time
from uuid import UUID

from app.ai.garment_analysis.analyzer import GarmentAnalyzer
from app.ai.gateway.exceptions import LLMCancelledError
from app.ai.gateway.ollama_gateway import build_ollama_gateway
from app.ai.providers.factory import build_vision_provider
from app.config.settings import settings
from app.core.exceptions import ClothingItemNotFoundError
from app.database.database import SessionLocal
from app.events.projections import ClothingItemProjection, OutfitProjection
from app.repositories.category_repository import CategoryRepository
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.event_repository import EventRepository
from app.services.clothing_item_service import ClothingItemService
from app.services.event_store_service import EventStoreService
from app.services.garment_analysis_queue import analysis_cancelled, bind_analysis_cancel

logger = logging.getLogger(__name__)


def _build_clothing_service(db, *, with_analyzer: bool = True) -> ClothingItemService:  # noqa: ANN001
    gateway = None
    analyzer = None
    if with_analyzer:
        gateway = build_ollama_gateway(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            timeout_seconds=settings.ollama_timeout_seconds,
            lock_wait_timeout_seconds=settings.ollama_lock_wait_timeout_seconds,
            num_ctx=settings.ollama_num_ctx,
            keep_alive=settings.ollama_keep_alive,
        )
        vision = build_vision_provider(settings, gateway)
        analyzer = GarmentAnalyzer(
            llm_gateway=gateway,
            vision_model=settings.ollama_vision_model or None,
            vision_provider=vision,
        )
    event_store = EventStoreService(
        EventRepository(db),
        clothing_projection=ClothingItemProjection(db),
        outfit_projection=OutfitProjection(db),
    )
    return ClothingItemService(
        ClothingItemRepository(db),
        CategoryRepository(db),
        garment_analyzer=analyzer,
        event_store=event_store,
    )


def _mark_job_failed(
    *,
    user_id: UUID,
    item_id: UUID,
    variants: dict[str, str],
    detected_format: str,
    queue_wait_ms: int,
    analysis_ms: int,
) -> None:
    db = SessionLocal()
    try:
        service = _build_clothing_service(db, with_analyzer=False)
        service._mark_analysis_failed(  # noqa: SLF001 - worker failure boundary updates persisted state
            user_id=user_id,
            item_id=item_id,
            variants=variants,
            detected_format=detected_format,
        )
        logger.info(
            "garment_analysis_job_finished item_id=%s queue_wait_ms=%d analysis_ms=%d status=failed",
            item_id,
            queue_wait_ms,
            analysis_ms,
        )
    finally:
        db.close()


def run_clothing_analysis_job(
    *,
    user_id: UUID,
    item_id: UUID,
    image_bytes: bytes,
    variants: dict[str, str],
    perceptual_hash: str | None,
    detected_format: str,
    queue_wait_ms: int,
) -> None:
    """Run one queued Vision analysis in a fresh DB/service scope."""
    analysis_started = time.perf_counter()
    bind_analysis_cancel(f"clothing-analysis:{item_id}")
    if analysis_cancelled():
        logger.info("garment_analysis_job_stopped item_id=%s reason=deleted", item_id)
        return
    db = SessionLocal()
    try:
        service = _build_clothing_service(db)
        service.process_queued_image_analysis(
            user_id=user_id,
            item_id=item_id,
            image_bytes=image_bytes,
            variants=variants,
            perceptual_hash=perceptual_hash,
            detected_format=detected_format,
            queue_wait_ms=queue_wait_ms,
        )
    except (LLMCancelledError, ClothingItemNotFoundError):
        logger.info("garment_analysis_job_stopped item_id=%s reason=deleted", item_id)
    except Exception as exc:
        analysis_ms = int((time.perf_counter() - analysis_started) * 1000)
        logger.error(
            "garment_analysis_job_unexpected_failure item_id=%s queue_wait_ms=%d analysis_ms=%d failure_type=%s",
            item_id,
            queue_wait_ms,
            analysis_ms,
            type(exc).__name__,
        )
        try:
            _mark_job_failed(
                user_id=user_id,
                item_id=item_id,
                variants=variants,
                detected_format=detected_format,
                queue_wait_ms=queue_wait_ms,
                analysis_ms=analysis_ms,
            )
        except Exception as exc:
            logger.error("garment_analysis_job_failed_state_update_failed item_id=%s failure_type=%s",
                         item_id, type(exc).__name__)
    finally:
        db.close()
