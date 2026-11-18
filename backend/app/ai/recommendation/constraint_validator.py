"""Deterministic post-AI outfit validation. AI cannot override these rules."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.ai.providers.fashion import FashionHardConstraints
from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.recommendation.footwear import is_heeled_footwear
from app.ai.recommendation.outfit_validator import validate_outfit_structure
from app.ai.schemas.wardrobe_context import WardrobeItemContext


@dataclass(frozen=True)
class ConstraintValidation:
    ok: bool
    reasons: tuple[str, ...]
    pieces: tuple[WardrobeItemContext, ...]


def validate_fashion_selection(
    selected_ids: list[UUID],
    *,
    items_by_id: dict[UUID, WardrobeItemContext],
    allowed_ids: set[UUID],
    constraints: FashionHardConstraints,
) -> ConstraintValidation:
    reasons: list[str] = []
    if not selected_ids:
        return ConstraintValidation(False, ("empty_outfit",), ())
    if len(selected_ids) != len(set(selected_ids)):
        reasons.append("duplicate_ids")
    unknown = [item_id for item_id in selected_ids if item_id not in items_by_id]
    if unknown:
        reasons.append("unknown_item")
    outside = [item_id for item_id in selected_ids if item_id not in allowed_ids]
    if outside:
        reasons.append("id_outside_candidates")
    missing_required = [
        item_id for item_id in constraints.must_include_item_ids if item_id not in selected_ids
    ]
    if missing_required:
        reasons.append("missing_must_include")
    missing_locked = [
        item_id for item_id in constraints.locked_item_ids if item_id not in selected_ids
    ]
    if missing_locked:
        reasons.append("missing_locked_item")
    excluded = [item_id for item_id in selected_ids if item_id in set(constraints.must_exclude_item_ids)]
    if excluded:
        reasons.append("excluded_item")
    signature = frozenset(selected_ids)
    for rejected in constraints.rejected_signatures:
        if frozenset(rejected) == signature:
            reasons.append("rejected_signature")
            break
    pieces = tuple(items_by_id[item_id] for item_id in selected_ids if item_id in items_by_id)
    if pieces:
        structure_ok, structure_reasons = validate_outfit_structure(
            pieces,
            require_footwear=constraints.require_footwear,
        )
        if not structure_ok:
            reasons.extend(structure_reasons)
        if constraints.no_heels:
            for item in pieces:
                bucket = engine_bucket(item.category, item.name, metadata=item.fashion_metadata)
                if bucket == "shoe" and is_heeled_footwear(item):
                    reasons.append("no_heels_violation")
                    break
    unique_reasons = tuple(dict.fromkeys(reasons))
    return ConstraintValidation(ok=not unique_reasons, reasons=unique_reasons, pieces=pieces)
