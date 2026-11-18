"""Occasion and dress code evaluator."""

from __future__ import annotations

from app.ai.fashion_intelligence.evaluators._utils import (
    build_result,
    dress_codes_from_context,
    item_categories,
    item_styles,
    occasion_requested,
    score_dress_code_alignment,
)
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.recommendation.calendar_styling import classify_occasion_type

_SPORT_OCCASIONS = frozenset(
    {"gym", "workout", "sport", "fitness", "athletic", "yoga", "running", "training"}
)
_SPORT_CATEGORY_TOKENS = frozenset(
    {"sneaker", "legging", "jogger", "athletic", "sports", "track", "hoodie", "tank", "shorts"}
)
_FORMAL_CATEGORY_TOKENS = frozenset(
    {"blazer", "suit", "heel", "oxford", "dress shirt", "pencil skirt", "loafer"}
)
_DRESSY_OCCASIONS = frozenset({"wedding", "formal event", "cocktail", "elegant evening"})
_CASUAL_STYLE_TOKENS = frozenset({"casual", "everyday", "streetwear", "athleisure"})
_CASUAL_SUBTYPE_TOKENS = frozenset({"sweater", "cardigan", "hoodie", "sweatshirt"})
_CASUAL_TEXTURE_TOKENS = frozenset({"knit", "ribbed", "chunky", "fleece"})


def _effective_occasion(context: CandidateEvaluationContext) -> str:
    if context.calendar_occasion and context.styling_target_date is not None:
        return context.calendar_occasion.lower().replace("_", " ")
    return occasion_requested(context)


class OccasionEvaluator:
    module_id = "occasion"
    name = "Occasion Rules"
    dimension_key = "occasion"

    def evaluate(
        self,
        candidate: OutfitCandidateBrief,
        context: CandidateEvaluationContext,
    ):
        occasion = _effective_occasion(context)
        categories = item_categories(candidate)
        joined_categories = " ".join(categories)
        styles = " ".join(item_styles(candidate))
        principles: list[str] = []
        score = 7.0
        confidence = 0.5

        if context.scheduled_events_prompt:
            principles.append("Scheduled calendar events")
            confidence = 0.82

        if not occasion:
            return build_result(
                module_id=self.module_id,
                name=self.name,
                score=7.0,
                confidence=confidence,
                principles=principles or ["Occasion match"],
                explanation="No specific occasion constraint was provided.",
            )

        occasion_type = classify_occasion_type(occasion)
        if context.calendar_occasion and context.styling_target_date is not None:
            principles.append(f"Calendar {occasion_type} occasion")

        for dress_code in dress_codes_from_context(context):
            adjustment, dress_principles = score_dress_code_alignment(categories, dress_code)
            score += adjustment
            principles.extend(dress_principles)

        if context.calendar_dress_code:
            dress_blob = context.calendar_dress_code.lower()
            if "formal" in dress_blob or "business" in dress_blob:
                if any(token in joined_categories for token in _FORMAL_CATEGORY_TOKENS):
                    score += 1.5
                    principles.append("Calendar dress code alignment")
                if "sneaker" in joined_categories:
                    score -= 1.5
                    principles.append("Calendar formality mismatch")

        if occasion_type == "Sport" or any(token in occasion for token in _SPORT_OCCASIONS):
            principles.append("Activewear appropriateness")
            sport_matches = sum(1 for token in _SPORT_CATEGORY_TOKENS if token in joined_categories)
            if sport_matches:
                score += min(2.5, 1.0 + sport_matches * 0.5)
            if any(token in joined_categories for token in _FORMAL_CATEGORY_TOKENS):
                score -= 2.5
                principles.append("Sport occasion formality mismatch")
        elif occasion in {"wedding", "formal event", "cocktail"} or occasion_type == "Formal":
            if "sneaker" in joined_categories:
                score -= 2.0
                principles.append("Formality mismatch")
            else:
                principles.extend(["Dress code", "Luxury level"])
                score += 1.8
            penalty, penalty_principles = _formal_incompatibility_penalty(candidate)
            if penalty:
                score -= penalty
                principles.extend(penalty_principles)
        elif occasion in {"work", "office", "business"} or occasion_type == "Formal":
            principles.extend(["Professionalism", "Business"])
            if any(token in joined_categories for token in ("blazer", "trouser", "loafer", "heel")):
                score += 1.5
            if "sneaker" in joined_categories and "heel" not in joined_categories:
                score -= 0.8
        elif occasion in {"casual", "everyday", "weekend"} or occasion_type == "Casual":
            principles.append("Smart casual")
            score += 1.0
        else:
            principles.append("Occasion match")
            score += 0.8

        if "quiet luxury" in styles or "classic" in styles:
            if occasion_type != "Sport":
                principles.append("Refined occasion fit")
                score += 0.5

        return build_result(
            module_id=self.module_id,
            name=self.name,
            score=score,
            confidence=confidence,
            principles=principles,
            explanation=(
                "Occasion appropriateness and dress-code alignment were assessed, "
                "with scheduled calendar events taking priority when present."
            ),
        )


def _formal_incompatibility_penalty(candidate: OutfitCandidateBrief) -> tuple[float, list[str]]:
    """Penalize low-formality casual knitwear for dressy occasions from metadata."""
    penalty = 0.0
    principles: list[str] = []
    for item in candidate.items:
        category = str(item.get("category") or "").lower()
        subcategory = str(item.get("subcategory") or "").lower().replace("_", " ")
        texture = str(item.get("texture") or "").lower().replace("_", " ")
        material = str(item.get("material") or "").lower().replace("_", " ")
        style_blob = " ".join(
            str(item.get(key) or "").lower().replace("_", " ")
            for key in ("style", "style_profiles", "occasion")
        )
        formality_raw = str(item.get("formality_score") or "").strip()
        try:
            formality = int(formality_raw)
        except ValueError:
            formality = None
        casual_knitwear = (
            any(token in category for token in _CASUAL_SUBTYPE_TOKENS)
            or any(token in subcategory for token in _CASUAL_SUBTYPE_TOKENS)
            or any(token in texture for token in _CASUAL_TEXTURE_TOKENS)
            or any(token in material for token in _CASUAL_TEXTURE_TOKENS)
        )
        casual_metadata = any(token in style_blob for token in _CASUAL_STYLE_TOKENS)
        low_formality = formality is not None and formality <= 4
        if casual_knitwear and (low_formality or casual_metadata):
            penalty += 2.8 if low_formality else 1.6
            name = str(item.get("name") or "casual knitwear").strip()
            principles.append(f"Formal occasion mismatch: {name}")
    return min(4.0, penalty), principles
