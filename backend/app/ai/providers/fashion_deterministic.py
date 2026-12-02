"""Deterministic Fashion Brain: pick the highest-ranked precomposed candidate."""

from __future__ import annotations

from app.ai.providers.fashion import FashionPlan, FashionPlanRequest


class DeterministicFashionProvider:
    """No LLM. Uses Assorti candidate ranking order (first outfit wins)."""

    name = "deterministic"

    def compose(self, request: FashionPlanRequest) -> FashionPlan:
        locked = list(request.hard_constraints.locked_item_ids)
        must = list(request.hard_constraints.must_include_item_ids)
        rejected = {frozenset(sig) for sig in request.hard_constraints.rejected_signatures}
        for outfit in request.candidate_outfit_ids:
            signature = frozenset(outfit)
            if signature in rejected:
                continue
            if locked and not set(locked).issubset(signature):
                continue
            if must and not set(must).issubset(signature):
                continue
            return FashionPlan(
                selected_item_ids=list(outfit),
                reasoning_tags=["deterministic_rank"],
                style_direction=request.styling_context.desired_style,
                explanation=_deterministic_explanation(request, list(outfit)),
                confidence=0.7,
                provider=self.name,
                model="rule-based-engine",
                used_fallback=False,
            )
        if request.candidate_outfit_ids:
            return FashionPlan(
                selected_item_ids=list(request.candidate_outfit_ids[0]),
                reasoning_tags=["deterministic_rank"],
                style_direction=request.styling_context.desired_style,
                explanation=_deterministic_explanation(request, list(request.candidate_outfit_ids[0])),
                confidence=0.55,
                provider=self.name,
                model="rule-based-engine",
                used_fallback=True,
            )
        ids = [item.id for item in request.candidate_items]
        return FashionPlan(
            selected_item_ids=ids[:3],
            reasoning_tags=["deterministic_incomplete"],
            explanation=_insufficient_explanation(request.response_language),
            confidence=0.2,
            provider=self.name,
            model="rule-based-engine",
            used_fallback=True,
        )


def _deterministic_explanation(request: FashionPlanRequest, selected_ids: list) -> str:
    if (request.response_language or "").startswith("he"):
        return "נבחר מהארון שלך לפי ההתאמה לאירוע."
    pieces = _piece_phrase(request, selected_ids)
    verb = "works" if pieces.startswith("The ") and " and " not in pieces and "," not in pieces else "work"
    because = "because they share one level of formality and the colours sit in the same register."
    occasion = _display_occasion(request.styling_context.occasion) or _display_occasion(
        request.styling_context.free_text_occasion
    )
    if occasion:
        return f"{pieces} {verb} for {occasion} {because}"
    return f"{pieces} {verb} together {because}"


def _display_occasion(occasion: str | None) -> str | None:
    cleaned = " ".join((occasion or "").replace("_", " ").replace("-", " ").split())
    if not cleaned:
        return None
    return cleaned[:1].upper() + cleaned[1:]


def _piece_phrase(request: FashionPlanRequest, selected_ids: list) -> str:
    by_id = {item.id: item for item in request.candidate_items}
    labels: list[str] = []
    for item_id in selected_ids:
        item = by_id.get(item_id)
        if item is None:
            continue
        label = " ".join((item.subtype or item.category or "").replace("_", " ").split())
        if label:
            labels.append(label.lower())
    if not labels:
        return "These pieces"
    if len(labels) == 1:
        return f"The {labels[0]}"
    if len(labels) == 2:
        return f"The {labels[0]} and {labels[1]}"
    return f"The {', '.join(labels[:-1])}, and {labels[-1]}"


def _insufficient_explanation(language: str) -> str:
    if (language or "").startswith("he"):
        return "אין מספיק פריטים בארון להשלים את הלוק."
    return "There aren't enough wardrobe pieces to complete this look."
