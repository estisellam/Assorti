"""Cluster outfit candidates and select diverse fashion-family representatives."""

from __future__ import annotations

from uuid import UUID

from app.ai.intelligence.color_utils import is_neutral, normalize_colors
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.metadata_resolver import resolve_garment_metadata
from app.ai.recommendation.outfit_diversity import silhouette_family, statement_item_id
from app.ai.schemas.wardrobe_context import WardrobeItemContext


def select_diverse_candidates(
    candidates: list[OutfitCandidate],
    *,
    items_by_id: dict[UUID, WardrobeItemContext],
    pool_size: int = 30,
    select_count: int = 12,
    explore: bool = False,
) -> list[OutfitCandidate]:
    """Return a diverse shortlist from a larger scored candidate pool."""
    if not candidates:
        return []
    if len(candidates) <= select_count:
        return candidates

    pool = candidates[:pool_size]
    clusters: dict[tuple[str, ...], list[OutfitCandidate]] = {}
    for candidate in pool:
        signature = _cluster_signature(candidate.item_ids, items_by_id)
        clusters.setdefault(signature, []).append(candidate)

    selected: list[OutfitCandidate] = []
    cluster_items = sorted(
        clusters.items(),
        key=lambda item: max(entry.score for entry in item[1]),
        reverse=True,
    )
    if explore:
        cluster_items = sorted(
            clusters.items(),
            key=lambda item: (
                -len(item[1]),
                max(entry.score for entry in item[1]),
            ),
        )

    for _signature, members in cluster_items:
        members.sort(key=lambda entry: entry.score, reverse=True)
        selected.append(members[0])
        if len(selected) >= select_count:
            break

    if len(selected) < select_count:
        seen = {candidate.item_ids for candidate in selected}
        for candidate in pool:
            if candidate.item_ids in seen:
                continue
            selected.append(candidate)
            seen.add(candidate.item_ids)
            if len(selected) >= select_count:
                break

    selected.sort(key=lambda entry: entry.score, reverse=True)
    return selected[:select_count]


def _cluster_signature(
    item_ids: tuple[UUID, ...],
    items_by_id: dict[UUID, WardrobeItemContext],
) -> tuple[str, ...]:
    pieces = tuple(items_by_id[item_id] for item_id in item_ids if item_id in items_by_id)
    if not pieces:
        return ("unknown",)

    silhouette = silhouette_family(pieces)
    palette = _palette_family(pieces)
    statement = statement_item_id(pieces)
    structure = _structure_family(pieces)
    style_family = _style_family(pieces)
    footwear = _footwear_family(pieces)

    return (
        silhouette,
        palette,
        str(statement) if statement else "no_statement",
        structure,
        style_family,
        footwear,
    )


def _palette_family(pieces: tuple[WardrobeItemContext, ...]) -> str:
    colors = normalize_colors(
        [
            resolve_garment_metadata(item).primary_color or item.color or ""
            for item in pieces
        ]
    )
    if not colors:
        return "neutral"
    non_neutral = [color for color in colors if not is_neutral(color)]
    if not non_neutral:
        return "neutral"
    if len(non_neutral) == 1:
        return f"accent_{non_neutral[0]}"
    return "multi_" + "_".join(sorted(non_neutral[:3]))


def _structure_family(pieces: tuple[WardrobeItemContext, ...]) -> str:
    count = len(pieces)
    if count == 1:
        return "solo"
    if count == 2:
        return "duo"
    if count == 3:
        return "trio"
    return "layered"


def _style_family(pieces: tuple[WardrobeItemContext, ...]) -> str:
    styles: list[str] = []
    for item in pieces:
        metadata = resolve_garment_metadata(item)
        top_style = metadata.top_style()
        if top_style:
            styles.append(top_style.lower().replace(" ", "_"))
    if not styles:
        return "mixed"
    if len(set(styles)) == 1:
        return styles[0]
    return "mixed"


def _footwear_family(pieces: tuple[WardrobeItemContext, ...]) -> str:
    for item in pieces:
        lowered = f"{item.category} {item.name}".lower()
        if any(token in lowered for token in ("heel", "pump", "stiletto")):
            return "heels"
        if any(token in lowered for token in ("sneaker", "trainer")):
            return "sneakers"
        if any(token in lowered for token in ("loafer", "flat", "ballet")):
            return "flats"
        if "boot" in lowered:
            return "boots"
    return "none"
