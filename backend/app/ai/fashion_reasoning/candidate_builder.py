"""Build outfit candidate briefs for the fashion reasoning agent."""

from __future__ import annotations

from uuid import UUID

from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.metadata_resolver import resolve_garment_metadata
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.schemas.wardrobe_context import WardrobeContext, WardrobeItemContext


def build_candidate_briefs(
    *,
    candidates: list[OutfitCandidate],
    wardrobe_context: WardrobeContext,
    items_by_id: dict[UUID, WardrobeItemContext] | None = None,
) -> list[OutfitCandidateBrief]:
    """Serialize engine candidates for fashion intelligence evaluation."""
    item_lookup = _index_items(wardrobe_context)
    if items_by_id:
        item_lookup = {**item_lookup, **items_by_id}
    briefs: list[OutfitCandidateBrief] = []
    for index, candidate in enumerate(candidates):
        items = [item_lookup[item_id] for item_id in candidate.item_ids if item_id in item_lookup]
        briefs.append(
            OutfitCandidateBrief(
                candidate_index=index,
                item_ids=list(candidate.item_ids),
                engine_score=candidate.score,
                items=[_serialize_item(item) for item in items],
                rationale_tags=list(candidate.rationale_tags),
            )
        )
    return briefs


def _index_items(wardrobe_context: WardrobeContext) -> dict[UUID, WardrobeItemContext]:
    indexed: dict[UUID, WardrobeItemContext] = {}
    for collection_name in ("wardrobe_items", "favorite_items", "recently_added"):
        for item in getattr(wardrobe_context, collection_name):
            indexed[item.id] = item
    return indexed


def _serialize_item(item: WardrobeItemContext) -> dict[str, str]:
    metadata = resolve_garment_metadata(item)
    style_profiles = [
        entry.value for entry in metadata.style_profiles if entry.value.strip()
    ]
    top_style = metadata.top_style() or ""
    return {
        "id": str(item.id),
        "name": item.name,
        "category": item.category,
        "color": metadata.primary_color or item.color or "",
        "material": metadata.material or "",
        "texture": metadata.texture or "",
        "subcategory": metadata.subcategory or "",
        "layer_role": metadata.layer_role or "",
        "formality_score": str(metadata.formality_score or ""),
        "style": top_style,
        "style_profiles": ", ".join(style_profiles),
        "fit": metadata.fit or "",
        "length": metadata.length or "",
        "season": ", ".join(metadata.suitable_seasons) or (item.season or ""),
        "occasion": ", ".join(metadata.occasions) or (item.occasion or ""),
    }
