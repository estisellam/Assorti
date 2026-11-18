"""Deterministic stylist copy for outfit slot completion."""

from __future__ import annotations

from uuid import UUID

from app.ai.recommendation.outfit_slot_engine import SlotCandidateScore
from app.ai.recommendation.outfit_validator import category_bucket
from app.ai.schemas.wardrobe_context import WardrobeItemContext


def explain_slot_completion(
    *,
    slot: str,
    selected_item: WardrobeItemContext | None,
    outfit_items: list[WardrobeItemContext],
    style: str | None,
    occasion: str | None,
    alternatives: tuple[UUID, ...],
    items_by_id: dict[UUID, WardrobeItemContext],
    wardrobe_gap: bool = False,
    gap_suggestion: str | None = None,
    candidate_scores: tuple[SlotCandidateScore, ...] = (),
) -> str:
    """Build a concise stylist explanation for a completed slot."""
    if wardrobe_gap or selected_item is None:
        focal = _focal_item(outfit_items)
        focal_name = focal.name.lower() if focal else "this look"
        slot_label = slot.replace("_", " ")
        if not candidate_scores:
            return (
                f"I looked through your wardrobe, but that's actually your only suitable "
                f"{slot_label} for this look. If you'd like, I can restyle the outfit around "
                f"different {slot_label} instead."
            )
        return _explain_wardrobe_gap(
            slot=slot,
            focal_name=focal_name,
            candidate_scores=candidate_scores,
            gap_suggestion=gap_suggestion,
        )

    focal = _focal_item(outfit_items)
    focal_phrase = f"your {focal.name.lower()}" if focal else "the current look"
    item_label = selected_item.name
    color = (selected_item.color or "").strip()
    color_phrase = f" {color.lower()}" if color else ""

    if slot == "shoes":
        lead = f"I found your{color_phrase} {item_label.lower()} in the wardrobe."
        reason = _shoe_selection_reason(
            shoe=selected_item,
            focal=focal,
            style=style,
            occasion=occasion,
            outfit_items=outfit_items,
        )
        message = f"{lead} {reason}"
        if alternatives:
            alt_names = [
                items_by_id[alt_id].name.lower()
                for alt_id in alternatives[:2]
                if alt_id in items_by_id
            ]
            if alt_names:
                message += (
                    f" Your {alt_names[0]} would be a good second option if you want a slightly different feel."
                )
        return message

    return (
        f"I added your {item_label.lower()} from the wardrobe to complete {focal_phrase}. "
        f"It supports the {_style_label(style)} direction without overpowering the look."
    )


def _shoe_selection_reason(
    *,
    shoe: WardrobeItemContext,
    focal: WardrobeItemContext | None,
    style: str | None,
    occasion: str | None,
    outfit_items: list[WardrobeItemContext],
) -> str:
    focal_name = focal.name.lower() if focal else "the look"
    palette = [item.color.lower() for item in outfit_items if item.color]
    shoe_color = (shoe.color or "").lower()
    palette_phrase = ", ".join(dict.fromkeys(palette[:3])) if palette else "the palette"
    tone = _occasion_tone(occasion, style)
    if shoe_color and palette and shoe_color in {"beige", "nude", "tan", "black", "white", "neutral"}:
        return (
            f"They ground {focal_name} without competing: the {shoe_color} finish supports "
            f"your {palette_phrase} palette and keeps the silhouette {_occasion_tone(occasion, style)}."
        )
    if shoe_color:
        return (
            f"They complement {focal_name}: the {shoe_color} tone works with your {palette_phrase} "
            f"combination and keeps the overall line {_occasion_tone(occasion, style)}."
        )
    return (
        f"They are the strongest owned option for {focal_name} and keep the look {tone} "
        f"without pulling focus from the main piece."
    )


def _explain_wardrobe_gap(
    *,
    slot: str,
    focal_name: str,
    candidate_scores: tuple[SlotCandidateScore, ...],
    gap_suggestion: str | None,
) -> str:
    """Explain why each owned candidate was rejected before suggesting a gap fill."""
    evaluated = [entry for entry in candidate_scores if entry.score > 0 or entry.rejected]
    if not evaluated:
        suggestion = gap_suggestion or "A neutral shoe would complete the outfit."
        return (
            f"I couldn't find any owned {slot} to pair with {focal_name}. "
            f"{suggestion}"
        )

    lines = [f"I reviewed your owned {slot} for {focal_name}:"]
    for entry in evaluated[:4]:
        if entry.rejected and entry.rejection_reason:
            lines.append(
                f"- {entry.item_name}: ruled out ({entry.rejection_reason.replace('_', ' ')})."
            )
        else:
            lines.append(f"- {entry.item_name}: scored {entry.score:.1f}.")
    suggestion = gap_suggestion or "A neutral shoe would complete the outfit."
    lines.append(f"None felt strong enough to finish the look. {suggestion}")
    return " ".join(lines)


def _focal_item(items: list[WardrobeItemContext]) -> WardrobeItemContext | None:
    for item in items:
        if category_bucket(item.category, item.name) == "dress":
            return item
    for item in items:
        if category_bucket(item.category, item.name) in {"top", "bottom"}:
            return item
    return items[0] if items else None


def _occasion_tone(occasion: str | None, style: str | None) -> str:
    if occasion in {"casual", "weekend", "vacation"}:
        return "casual-polished"
    if style in {"quiet_luxury", "old_money", "classic", "business"}:
        return "refined"
    if style in {"streetwear", "sporty"}:
        return "relaxed"
    return "balanced"


def _style_label(style: str | None) -> str:
    if not style:
        return "current"
    return style.replace("_", " ")


__all__ = ["explain_slot_completion"]
