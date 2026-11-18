"""Retrieve a diverse, constrained candidate set. Never send the full wardrobe."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.ai.providers.fashion import FashionCandidateItem
from app.ai.recommendation.engine import OutfitCandidate, OutfitCandidateEngine
from app.ai.recommendation.metadata_resolver import resolve_garment_metadata
from app.ai.recommendation.outfit_validator import filter_exclusive_valid_candidates
from app.ai.schemas.wardrobe_context import WardrobeContext, WardrobeItemContext

# 12 complete looks keeps diversity without flooding the Fashion Brain.
MAX_OUTFIT_CANDIDATES = 12
# Unique garments across those looks; enough for composition without full wardrobe.
MAX_CANDIDATE_ITEMS = 48


@dataclass(frozen=True)
class CandidatePool:
    outfits: list[OutfitCandidate]
    items: list[FashionCandidateItem]
    items_by_id: dict[UUID, WardrobeItemContext]
    allowed_ids: set[UUID]


def retrieve_candidate_pool(
    *,
    engine: OutfitCandidateEngine,
    wardrobe_context: WardrobeContext,
    items_by_id: dict[UUID, WardrobeItemContext],
    occasion: str | None,
    season: str | None,
    style: str | None,
    stylist_brief: object | None,
    footwear_preference: str | None = None,
    color_constraints: tuple[str, ...] = (),
    user_constraints: object | None = None,
    wardrobe_index: object | None = None,
    limit: int = MAX_OUTFIT_CANDIDATES,
) -> CandidatePool:
    """Deterministic retrieval: availability, constraints, compatibility, diversity."""
    raw = engine.generate_candidates(
        wardrobe_context=wardrobe_context,
        occasion=occasion,
        season=season,
        style=style,
        stylist_brief=stylist_brief,  # type: ignore[arg-type]
        footwear_preference=footwear_preference,
        color_constraints=color_constraints,
        user_constraints=user_constraints,  # type: ignore[call-arg]
        wardrobe_index=wardrobe_index,  # type: ignore[call-arg]
        limit=limit,
    )
    outfits = filter_exclusive_valid_candidates(
        [candidate for candidate in raw if candidate.item_ids],
        items_by_id=items_by_id,
    )
    seen: list[UUID] = []
    for outfit in outfits:
        for item_id in outfit.item_ids:
            if item_id in items_by_id and item_id not in seen:
                seen.append(item_id)
            if len(seen) >= MAX_CANDIDATE_ITEMS:
                break
        if len(seen) >= MAX_CANDIDATE_ITEMS:
            break
    items = [_to_candidate_item(items_by_id[item_id]) for item_id in seen]
    allowed = set(seen)
    return CandidatePool(
        outfits=outfits,
        items=items,
        items_by_id={item_id: items_by_id[item_id] for item_id in seen},
        allowed_ids=allowed,
    )


def pool_from_outfits(
    outfits: list[OutfitCandidate],
    items_by_id: dict[UUID, WardrobeItemContext],
) -> CandidatePool:
    bounded = outfits[:MAX_OUTFIT_CANDIDATES]
    seen: list[UUID] = []
    for outfit in bounded:
        for item_id in outfit.item_ids:
            if item_id in items_by_id and item_id not in seen:
                seen.append(item_id)
            if len(seen) >= MAX_CANDIDATE_ITEMS:
                break
        if len(seen) >= MAX_CANDIDATE_ITEMS:
            break
    items = [_to_candidate_item(items_by_id[item_id]) for item_id in seen]
    return CandidatePool(
        outfits=bounded,
        items=items,
        items_by_id={item_id: items_by_id[item_id] for item_id in seen},
        allowed_ids=set(seen),
    )


def _to_candidate_item(item: WardrobeItemContext) -> FashionCandidateItem:
    meta = resolve_garment_metadata(item)
    formality = ""
    if meta.formality_score is not None:
        formality = str(meta.formality_score)
    return FashionCandidateItem(
        id=item.id,
        category=item.category or "",
        subtype=meta.subcategory or meta.shoe_type or "",
        layer_role=meta.layer_role or "",
        color=meta.primary_color or item.color or "",
        secondary_colors=list(meta.secondary_colors or []),
        material=meta.material or "",
        fit=meta.fit or "",
        pattern=meta.pattern or "",
        pattern_scale=meta.pattern_scale or "",
        length=meta.length or "",
        texture=meta.texture or "",
        silhouette=meta.silhouette or meta.fit or "",
        formality=formality,
        season=", ".join(meta.suitable_seasons) or (item.season or ""),
        heel_category=meta.heel_category or "",
        engine_bucket=meta.engine_bucket or "",
    )
