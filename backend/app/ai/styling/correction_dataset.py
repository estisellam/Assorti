"""Helpers for future supervised Vision evaluation. No training pipeline."""

from __future__ import annotations

from typing import Any, Iterator

from app.ai.schemas.garment_metadata import GarmentFashionMetadata, resolve_label_source
from app.models.clothing_item import ClothingItem


def _label_source(meta: GarmentFashionMetadata) -> str:
    if meta.label_source in {"ai_confirmed", "ai_corrected", "human_manual"}:
        return meta.label_source
    return resolve_label_source(
        initial=meta.initial_prediction,
        vision_raw=meta.vision_raw,
        analysis_model=meta.analysis_model,
        user_corrected=meta.user_corrected,
    )


def eligible_for_model_eval(meta: GarmentFashionMetadata) -> bool:
    """Qwen accuracy eval requires an actual model prediction."""
    source = _label_source(meta)
    return (
        source in {"ai_confirmed", "ai_corrected"}
        and bool(meta.initial_prediction)
        and bool(meta.vision_raw)
        and (meta.analysis_model or "") not in {"legacy_fields", "image_decode_failed", "unavailable"}
    )


def eligible_for_supervised_training(item: ClothingItem, meta: GarmentFashionMetadata) -> bool:
    """Never treat production images as training data unless explicitly enabled."""
    from app.config.settings import settings

    if not settings.allow_model_training_export:
        return False
    if item.analysis_status != "confirmed" or not meta.confirmed_at:
        return False
    if not item.image_path:
        return False
    return _label_source(meta) in {"ai_confirmed", "ai_corrected", "human_manual"}


def supervised_record(item: ClothingItem) -> dict[str, Any] | None:
    """Build one export row if the item was human-confirmed."""
    if item.analysis_status != "confirmed":
        return None
    raw = item.fashion_metadata if isinstance(item.fashion_metadata, dict) else {}
    try:
        meta = GarmentFashionMetadata.model_validate(raw)
    except Exception:
        return None
    if not meta.confirmed_at:
        return None
    source = _label_source(meta)
    return {
        "item_id": str(item.id),
        "image_path": item.image_path,
        "provider": meta.analysis_provider,
        "model": meta.analysis_model,
        "prompt_version": meta.vision_prompt_version,
        "vision_raw": meta.vision_raw,
        "initial_prediction": meta.initial_prediction,
        "confirmed": {
            "engine_bucket": meta.engine_bucket,
            "subcategory": meta.subcategory,
            "primary_color": meta.primary_color,
            "secondary_colors": meta.secondary_colors,
            "color_distribution": meta.color_distribution,
            "pattern": meta.pattern,
            "pattern_detail": meta.pattern_detail,
            "material": meta.material,
            "length": meta.length,
            "sleeve_length": meta.sleeve_length,
            "neckline": meta.neckline,
            "shoe_type": meta.shoe_type,
            "heel_category": meta.heel_category,
        },
        "corrected_fields": meta.corrected_fields,
        "correction_diff": meta.correction_diff,
        "user_corrected": meta.user_corrected,
        "label_source": source,
        "eligible_for_model_eval": eligible_for_model_eval(meta),
        "eligible_for_supervised_training": eligible_for_supervised_training(item, meta),
        "analyzed_at": meta.analyzed_at,
        "confirmed_at": meta.confirmed_at,
    }


def iter_supervised_records(items: list[ClothingItem]) -> Iterator[dict[str, Any]]:
    for item in items:
        record = supervised_record(item)
        if record is not None:
            yield record
