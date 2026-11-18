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
                explanation=_deterministic_explanation(request.response_language),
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
                explanation=_deterministic_explanation(request.response_language),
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


def _deterministic_explanation(language: str) -> str:
    if (language or "").startswith("he"):
        return "נבחר מהארון שלך לפי ההתאמה לאירוע."
    return "Chosen from your wardrobe for this occasion."


def _insufficient_explanation(language: str) -> str:
    if (language or "").startswith("he"):
        return "אין מספיק פריטים בארון להשלים את הלוק."
    return "There aren't enough wardrobe pieces to complete this look."
