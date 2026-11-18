"""Score and select wardrobe items for a single outfit slot."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.ai.recommendation.active_outfit_state import ActiveOutfitState
from app.ai.recommendation.engine_buckets import bucket_for_slot, item_matches_slot as garment_matches_slot
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_item, score_outfit_combination
from app.ai.recommendation.outfit_validator import validate_outfit_structure
from app.ai.schemas.wardrobe_context import WardrobeItemContext

MIN_SLOT_ACCEPT_SCORE = 1.75


@dataclass(frozen=True)
class SlotCandidateScore:
    """Scored slot candidate with optional rejection reason."""

    item_id: UUID
    item_name: str
    score: float
    rejected: bool = False
    rejection_reason: str | None = None


@dataclass(frozen=True)
class SlotCompletionResult:
    """Outcome of completing one outfit slot from owned wardrobe items."""

    item_id: UUID
    score: float
    alternatives: tuple[UUID, ...] = ()
    wardrobe_gap: bool = False
    gap_suggestion: str | None = None
    candidate_scores: tuple[SlotCandidateScore, ...] = ()


def item_matches_slot(item: WardrobeItemContext, slot: str) -> bool:
    """Return True when a wardrobe item can fill the requested slot."""
    return garment_matches_slot(item.category, item.name, slot)


def retrieve_slot_candidates(
    *,
    slot: str,
    wardrobe_items: list[WardrobeItemContext],
    excluded_item_ids: tuple[UUID, ...] = (),
) -> list[WardrobeItemContext]:
    """Return wardrobe items eligible for the requested slot."""
    excluded = set(excluded_item_ids)
    return [
        item
        for item in wardrobe_items
        if item.id not in excluded and item_matches_slot(item, slot)
    ]


def complete_outfit_slot(
    *,
    slot: str,
    active_outfit: ActiveOutfitState,
    wardrobe_items: list[WardrobeItemContext],
    scoring_context: OutfitScoringContext,
    excluded_item_ids: tuple[UUID, ...] = (),
    previous_slot_item_id: UUID | None = None,
) -> SlotCompletionResult | None:
    """Select the strongest owned item for one outfit slot."""
    items_by_id = {item.id: item for item in wardrobe_items}
    current_slot_item_id = active_outfit.selected_items.get(slot)
    extras_matching_slot = tuple(
        item_id
        for item_id in active_outfit.extra_item_ids
        if item_id in items_by_id and item_matches_slot(items_by_id[item_id], slot)
    )
    if current_slot_item_id is None and extras_matching_slot:
        current_slot_item_id = extras_matching_slot[0]
    if previous_slot_item_id is None:
        previous_slot_item_id = current_slot_item_id
    replacing_existing = (
        slot in active_outfit.selected_items
        or previous_slot_item_id is not None
        or bool(extras_matching_slot)
    )
    base_pieces = [
        items_by_id[item_id]
        for slot_name, item_id in active_outfit.selected_items.items()
        if item_id in items_by_id and not (replacing_existing and slot_name == slot)
    ]
    for item_id in active_outfit.extra_item_ids:
        if item_id not in items_by_id:
            continue
        if item_id in {piece.id for piece in base_pieces}:
            continue
        if replacing_existing and item_matches_slot(items_by_id[item_id], slot):
            continue
        base_pieces.append(items_by_id[item_id])
    if not base_pieces and not replacing_existing:
        base_pieces = [
            items_by_id[item_id]
            for item_id in active_outfit.item_ids
            if item_id in items_by_id and not item_matches_slot(items_by_id[item_id], slot)
        ]
    if not base_pieces:
        return None

    excluded = set(excluded_item_ids)
    excluded.update(active_outfit.rejected_item_ids)
    if current_slot_item_id is not None:
        excluded.add(current_slot_item_id)
    if previous_slot_item_id is not None:
        excluded.add(previous_slot_item_id)
    excluded.update(extras_matching_slot)

    candidates = retrieve_slot_candidates(
        slot=slot,
        wardrobe_items=wardrobe_items,
        excluded_item_ids=tuple(excluded),
    )
    if not candidates:
        fallback_id = current_slot_item_id or active_outfit.selected_items.get(slot, base_pieces[0].id)
        return SlotCompletionResult(
            item_id=fallback_id,
            score=0.0,
            wardrobe_gap=True,
            gap_suggestion=_gap_suggestion_for_slot(slot, base_pieces, scoring_context),
            candidate_scores=(),
        )

    target_bucket = bucket_for_slot(slot)
    require_footwear = target_bucket == "shoe"
    ranked: list[tuple[WardrobeItemContext, float]] = []
    scored_diagnostics: list[SlotCandidateScore] = []
    for candidate in candidates:
        pieces = tuple([*base_pieces, candidate])
        combo_score = score_outfit_combination(pieces, scoring_context)
        valid, reasons = validate_outfit_structure(pieces, require_footwear=require_footwear)
        if not valid:
            scored_diagnostics.append(
                SlotCandidateScore(
                    item_id=candidate.id,
                    item_name=candidate.name,
                    score=combo_score,
                    rejected=target_bucket != "shoe",
                    rejection_reason=reasons[0] if reasons else "incompatible",
                )
            )
            if target_bucket == "shoe":
                item_score = score_item(candidate, scoring_context)
                ranked.append((candidate, item_score))
            continue
        ranked.append((candidate, combo_score))
        scored_diagnostics.append(
            SlotCandidateScore(
                item_id=candidate.id,
                item_name=candidate.name,
                score=combo_score,
            )
        )

    if not ranked:
        fallback_id = current_slot_item_id or active_outfit.selected_items.get(slot, base_pieces[0].id)
        return SlotCompletionResult(
            item_id=fallback_id,
            score=0.0,
            wardrobe_gap=True,
            gap_suggestion=_gap_suggestion_for_slot(slot, base_pieces, scoring_context),
            candidate_scores=tuple(scored_diagnostics),
        )

    ranked.sort(key=lambda entry: entry[1], reverse=True)
    winner, winner_score = ranked[0]
    if replacing_existing and current_slot_item_id is not None and winner.id == current_slot_item_id:
        return SlotCompletionResult(
            item_id=current_slot_item_id,
            score=winner_score,
            wardrobe_gap=True,
            gap_suggestion=_gap_suggestion_for_slot(slot, base_pieces, scoring_context),
            candidate_scores=tuple(scored_diagnostics),
        )
    # When the user explicitly replaces a slot, accept the strongest alternative
    # even if the absolute score is below the usual completion threshold.
    if not replacing_existing and winner_score < MIN_SLOT_ACCEPT_SCORE:
        return SlotCompletionResult(
            item_id=active_outfit.selected_items.get(slot, base_pieces[0].id),
            score=winner_score,
            wardrobe_gap=True,
            gap_suggestion=_gap_suggestion_for_slot(slot, base_pieces, scoring_context),
            candidate_scores=tuple(scored_diagnostics),
        )
    alternatives = tuple(item.id for item, _ in ranked[1:3])
    return SlotCompletionResult(
        item_id=winner.id,
        score=winner_score,
        alternatives=alternatives,
        candidate_scores=tuple(scored_diagnostics),
    )


def _gap_suggestion_for_slot(
    slot: str,
    base_pieces: list[WardrobeItemContext],
    context: OutfitScoringContext,
) -> str | None:
    if bucket_for_slot(slot) != "shoe":
        return None
    style = (context.style or "").lower().replace(" ", "_")
    if style in {"streetwear", "athleisure", "casual"}:
        return "A clean white sneaker would keep the look relaxed and modern."
    if style in {"quiet_luxury", "old_money", "classic", "business"}:
        return "A beige loafer or refined flat would balance the look with quiet polish."
    if style in {"romantic", "feminine"}:
        return "A nude heel or soft flat would complete the look without competing with the dress."
    return "A beige loafer or clean white sneaker would fill the gap, depending on whether you want the look polished or relaxed."


__all__ = [
    "SlotCandidateScore",
    "SlotCompletionResult",
    "complete_outfit_slot",
    "item_matches_slot",
    "retrieve_slot_candidates",
]
