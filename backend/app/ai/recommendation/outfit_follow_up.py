"""Classify follow-up messages against an active outfit."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from app.ai.recommendation.active_outfit_state import ActiveOutfitState
from app.ai.recommendation.outfit_completion import (
    OutfitCompletionRequest,
    is_outfit_completion_message,
    parse_outfit_completion,
)
from app.ai.recommendation.outfit_intent_patterns import is_outfit_generation_request
from app.ai.recommendation.thermal_semantics import is_cooler_refinement, removable_warm_slots
from app.ai.recommendation.outfit_refinement import (
    contextual_slot_fragment,
    is_outfit_refinement_request,
    parse_outfit_refinement,
    parse_outfit_context_refinement,
)
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeItemContext

_NEW_OUTFIT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:start\s+(?:over|fresh|again)|from\s+scratch)\b", re.I),
    re.compile(r"\bforget\s+(?:that|this|the)\s+(?:outfit|look)\b", re.I),
    re.compile(r"\bcreate\s+(?:a\s+)?completely\s+new\s+(?:outfit|look)\b", re.I),
)

_EXPLICIT_BUILD_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bbuild\s+me\s+(?:a|an)\b", re.I),
    re.compile(r"\bcreate\s+(?:a|an)\s+(?:outfit|look)\b", re.I),
    re.compile(r"\bput\s+together\s+(?:a|an)\b", re.I),
)


_SAVE_OUTFIT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsave(?:\s+it|\s+this|\s+the\s+look|\s+outfit|\s+look)\b", re.I),
    re.compile(r"\bkeep(?:\s+this|\s+the)\s+look\b", re.I),
    re.compile(r"\badd(?:\s+it|\s+this)\s+to\s+(?:my\s+)?outfits\b", re.I),
)

_REMOVE_SLOT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:remove|drop|without|no)\s+(?:the\s+)?(?:shoes?|jacket|blazer|coat|outerwear|bag)\b", re.I),
    re.compile(r"(?:בלי|ללא|תוריד[יי]?|תסיר[יי]?)\s+(?:את\s+)?(?:ה)?(?:נעליים|ז['׳]?קט|זקט|מעיל|תיק)"),
)


class FollowUpKind(str, Enum):
    """How a user message relates to the active outfit."""

    NONE = "none"
    COMPLETE_SLOT = "complete_slot"
    REPLACE_SLOT = "replace_slot"
    STYLE_ADJUST = "style_adjust"
    SAVE_OUTFIT = "save_outfit"
    NEW_OUTFIT = "new_outfit"
    AMBIGUOUS = "ambiguous"


@dataclass(frozen=True)
class ActiveOutfitFollowUp:
    """Structured follow-up intent for the active outfit."""

    kind: FollowUpKind
    completion_request: OutfitCompletionRequest | None = None
    clarification_question: str | None = None


def has_active_outfit_context(
    *,
    active_outfit: ActiveOutfitState | None,
    history: list[ConversationHistoryEntry],
) -> bool:
    """Return True when a recent generated outfit can be continued."""
    if active_outfit is not None and active_outfit.selected_items:
        return True
    from app.ai.recommendation.outfit_refinement import last_generated_outfit_item_ids

    return last_generated_outfit_item_ids(history) is not None


def is_explicit_new_outfit_request(message: str) -> bool:
    """Return True when the user clearly wants a fresh outfit."""
    normalized = message.strip()
    if not normalized:
        return False
    return any(pattern.search(normalized) for pattern in _NEW_OUTFIT_PATTERNS)


def is_ambiguous_new_outfit_with_active_context(message: str) -> bool:
    """Return True when the user may want a new outfit but an active look exists."""
    normalized = message.strip()
    if not normalized:
        return False
    if is_explicit_new_outfit_request(normalized):
        return False
    if not is_outfit_generation_request(normalized):
        return False
    return any(pattern.search(normalized) for pattern in _EXPLICIT_BUILD_PATTERNS)


def is_save_outfit_request(message: str) -> bool:
    """Return True when the user wants to save the active look."""
    normalized = message.strip()
    if not normalized:
        return False
    return any(pattern.search(normalized) for pattern in _SAVE_OUTFIT_PATTERNS)


def classify_outfit_follow_up(
    message: str,
    *,
    active_outfit: ActiveOutfitState | None,
    history: list[ConversationHistoryEntry],
    wardrobe_items: list[WardrobeItemContext] | None = None,
) -> ActiveOutfitFollowUp:
    """Decide whether the user is refining the active outfit or starting fresh."""
    normalized = message.strip()
    if not normalized:
        return ActiveOutfitFollowUp(kind=FollowUpKind.NONE)

    if not has_active_outfit_context(active_outfit=active_outfit, history=history):
        return ActiveOutfitFollowUp(kind=FollowUpKind.NONE)

    if is_explicit_new_outfit_request(normalized):
        return ActiveOutfitFollowUp(kind=FollowUpKind.NEW_OUTFIT)

    if is_save_outfit_request(normalized):
        return ActiveOutfitFollowUp(kind=FollowUpKind.SAVE_OUTFIT)

    if is_ambiguous_new_outfit_with_active_context(normalized):
        return ActiveOutfitFollowUp(
            kind=FollowUpKind.AMBIGUOUS,
            clarification_question=(
                "Are we finishing the current look, or would you like a completely new outfit?"
            ),
        )

    working_outfit = active_outfit
    if working_outfit is None or not working_outfit.selected_items:
        from app.ai.recommendation.active_outfit_state import build_active_outfit_from_items
        from app.ai.recommendation.outfit_refinement import last_generated_outfit_item_ids

        item_ids = last_generated_outfit_item_ids(history)
        if item_ids and wardrobe_items:
            working_outfit = build_active_outfit_from_items(
                item_ids,
                items_by_id={item.id: item for item in wardrobe_items},
            )

    if working_outfit is not None and is_cooler_refinement(normalized) and wardrobe_items:
        items_by_id = {item.id: item for item in wardrobe_items}
        removable_slots = removable_warm_slots(working_outfit, items_by_id=items_by_id)
        if removable_slots:
            return ActiveOutfitFollowUp(
                kind=FollowUpKind.REPLACE_SLOT,
                completion_request=OutfitCompletionRequest(
                    slot=removable_slots[0],
                    wardrobe_only=True,
                    replace_existing=False,
                    remove_existing=True,
                    show_alternatives=False,
                    temperature_context="cooler",
                ),
            )

    fragment_slot = contextual_slot_fragment(normalized)
    if fragment_slot:
        return ActiveOutfitFollowUp(
            kind=FollowUpKind.REPLACE_SLOT,
            completion_request=OutfitCompletionRequest(
                slot=fragment_slot,
                wardrobe_only=True,
                replace_existing=True,
                show_alternatives=True,
            ),
        )

    refinement = parse_outfit_refinement(
        normalized,
        history=history,
        wardrobe_items=wardrobe_items,
    )
    if refinement is not None and refinement.target_slots:
        remove_existing = any(pattern.search(normalized) for pattern in _REMOVE_SLOT_PATTERNS)
        return ActiveOutfitFollowUp(
            kind=FollowUpKind.REPLACE_SLOT,
            completion_request=OutfitCompletionRequest(
                slot=refinement.target_slots[0],
                additional_slots=tuple(refinement.target_slots[1:]),
                wardrobe_only=True,
                replace_existing=not remove_existing,
                remove_existing=remove_existing,
                show_alternatives=not remove_existing,
            ),
        )

    if working_outfit is None:
        return ActiveOutfitFollowUp(kind=FollowUpKind.NONE)

    if is_outfit_completion_message(normalized):
        completion = parse_outfit_completion(normalized, active_outfit=working_outfit)
        if completion is not None:
            kind = (
                FollowUpKind.REPLACE_SLOT
                if completion.replace_existing
                else FollowUpKind.COMPLETE_SLOT
            )
            return ActiveOutfitFollowUp(kind=kind, completion_request=completion)

    if is_outfit_refinement_request(normalized):
        season, temperature, environment = parse_outfit_context_refinement(normalized)
        if season or temperature or environment:
            return ActiveOutfitFollowUp(kind=FollowUpKind.NONE)
        fallback_ids = working_outfit.item_ids if working_outfit is not None else None
        refinement = parse_outfit_refinement(
            normalized,
            history=history,
            wardrobe_items=wardrobe_items,
            fallback_item_ids=fallback_ids,
        )
        if refinement is not None and (
            refinement.require_different_outfit
            or refinement.increase_boldness
            or refinement.increase_color
        ):
            return ActiveOutfitFollowUp(kind=FollowUpKind.NONE)
        if refinement is None:
            return ActiveOutfitFollowUp(kind=FollowUpKind.NONE)
        return ActiveOutfitFollowUp(kind=FollowUpKind.STYLE_ADJUST)

    return ActiveOutfitFollowUp(kind=FollowUpKind.NONE)


__all__ = [
    "ActiveOutfitFollowUp",
    "FollowUpKind",
    "classify_outfit_follow_up",
    "has_active_outfit_context",
    "is_ambiguous_new_outfit_with_active_context",
    "is_explicit_new_outfit_request",
]
