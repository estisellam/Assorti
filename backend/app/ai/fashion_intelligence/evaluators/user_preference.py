"""User preference personalization evaluator."""

from __future__ import annotations

from app.ai.fashion_intelligence.evaluators._utils import (
    build_result,
    item_colors,
    item_styles,
    style_requested,
)
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.preference_learning.schemas import PreferenceSignal, UserPreferenceProfile
from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.wardrobe_intelligence.goal_effects import apply_goal_effects_to_personalization
from app.ai.wardrobe_intelligence.schemas import GoalProfile


class UserPreferenceEvaluator:
    module_id = "user_preference"
    name = "User Preference"
    dimension_key = "personalization"

    def evaluate(
        self,
        candidate: OutfitCandidateBrief,
        context: CandidateEvaluationContext,
    ):
        colors = item_colors(candidate)
        styles = item_styles(candidate)
        principles: list[str] = []
        notes: list[str] = []
        score = 6.8
        confidence = 0.55

        profile = context.user_preference_profile
        if profile is not None and profile.has_signals():
            score, confidence, principles, notes = self._score_with_profile(
                candidate=candidate,
                profile=profile,
                colors=colors,
                styles=styles,
                base_score=score,
                base_confidence=confidence,
                goal_profile=context.goal_profile,
            )
        else:
            score, confidence, principles, notes = self._score_with_flat_preferences(
                context=context,
                candidate=candidate,
                colors=colors,
                styles=styles,
                base_score=score,
                base_confidence=confidence,
            )

        explanation = (
            " ".join(notes)
            if notes
            else "The outfit was scored against known user color and style preferences."
        )
        return build_result(
            module_id=self.module_id,
            name=self.name,
            score=score,
            confidence=confidence,
            principles=principles or ["Personalization"],
            explanation=explanation,
        )

    def _score_with_profile(
        self,
        *,
        candidate: OutfitCandidateBrief,
        profile: UserPreferenceProfile,
        colors: list[str],
        styles: list[str],
        base_score: float,
        base_confidence: float,
        goal_profile: GoalProfile | None = None,
    ) -> tuple[float, float, list[str], list[str]]:
        score = base_score
        confidence = base_confidence
        principles: list[str] = []
        notes: list[str] = []

        for signal in profile.favorite_colors:
            if self._color_matches(colors, signal.value):
                boost = 1.2 * signal.confidence
                score += boost
                principles.append(f"Favorite color: {signal.value}")
                notes.append(
                    self._preference_note(
                        f"neutral palettes match your consistently preferred {signal.value} combinations",
                        signal,
                    )
                )

        for signal in profile.disliked_colors:
            if self._color_matches(colors, signal.value):
                score -= 1.5 * signal.confidence
                principles.append(f"Disliked color: {signal.value}")
                notes.append(
                    f"Avoided {signal.value} tones based on your stated preferences "
                    f"(confidence {signal.confidence:.0%})."
                )

        for signal in profile.preferred_style_profiles:
            if self._style_matches(styles, signal.value):
                score += 0.9 * signal.confidence
                principles.append(f"Preferred style: {signal.value.replace('_', ' ')}")
                notes.append(
                    self._preference_note(
                        f"the {signal.value.replace('_', ' ')} direction matches your preferred style profile",
                        signal,
                    )
                )

        for signal in profile.preferred_color_harmonies:
            score += 0.35 * signal.confidence
            principles.append(f"Preferred harmony: {signal.value.replace('_', ' ')}")
            notes.append(
                self._preference_note(
                    f"{signal.value.replace('_', ' ')} color harmony aligns with your saved looks",
                    signal,
                )
            )

        shoe_category = self._candidate_shoe_category(candidate)
        if shoe_category:
            for signal in profile.favorite_shoe_categories:
                if shoe_category == signal.value:
                    score += 0.8 * signal.confidence
                    principles.append(f"Preferred footwear: {signal.value}")
                    notes.append(
                        self._preference_note(
                            f"{signal.value} match your preferred shoe category",
                            signal,
                        )
                    )
            for signal in profile.disliked_shoe_categories:
                if shoe_category == signal.value:
                    score -= 1.1 * signal.confidence
                    principles.append(f"Avoided footwear: {signal.value}")
                    notes.append(
                        f"Avoided {signal.value} based on your stated footwear preferences "
                        f"(confidence {signal.confidence:.0%})."
                    )

        selected_ids = {str(item_id) for item_id in candidate.item_ids}
        for signal in profile.frequently_selected_garment_ids:
            if signal.value in selected_ids:
                score += 0.5 * signal.confidence
                principles.append("Frequently selected garment")
                notes.append(
                    self._preference_note(
                        "this combination reuses pieces you select often",
                        signal,
                    )
                )

        for signal in profile.frequently_rejected_garment_ids:
            if signal.value in selected_ids:
                score -= 0.7 * signal.confidence
                principles.append("Previously rejected garment")
                notes.append(
                    f"A candidate includes a piece you recently rejected "
                    f"(confidence {signal.confidence:.0%})."
                )

        if profile.preferred_outfit_boldness is not None:
            score += 0.25 * profile.preferred_outfit_boldness.confidence
            principles.append("Preferred boldness level")
        if profile.preferred_formality is not None:
            score += 0.25 * profile.preferred_formality.confidence
            principles.append("Preferred formality level")

        score, principles, notes = apply_goal_effects_to_personalization(
            candidate=candidate,
            goal_profile=goal_profile,
            base_score=score,
            principles=principles,
            notes=notes,
        )

        confidence = min(0.95, max(confidence, 0.65 if notes else 0.55))
        return score, confidence, principles, notes

    def _score_with_flat_preferences(
        self,
        *,
        context: CandidateEvaluationContext,
        candidate: OutfitCandidateBrief,
        colors: list[str],
        styles: list[str],
        base_score: float,
        base_confidence: float,
    ) -> tuple[float, float, list[str], list[str]]:
        score = base_score
        confidence = base_confidence
        principles: list[str] = []
        notes: list[str] = []

        favorite_colors = {color.lower() for color in context.favorite_colors}
        avoided_colors = {color.lower() for color in context.avoided_colors}
        favorite_styles = {style.lower().replace("_", " ") for style in context.favorite_styles}
        avoided_styles = {style.lower().replace("_", " ") for style in context.avoided_styles}

        if favorite_colors and any(color in favorite_colors for color in colors):
            principles.append("Favorite colors")
            score += 1.2
            notes.append("The palette includes your favorite colors.")
        if avoided_colors and any(color in avoided_colors for color in colors):
            principles.append("Disliked colors")
            score -= 1.5
            notes.append("The palette includes colors you avoid.")

        requested_style = style_requested(context)
        if requested_style and any(requested_style in style for style in styles):
            principles.append("Requested style")
            score += 1.0
        if favorite_styles and any(
            any(favorite in style for favorite in favorite_styles) for style in styles
        ):
            principles.append("Preferred style profile")
            score += 0.8
        if avoided_styles and any(
            any(avoided in style for avoided in avoided_styles) for style in styles
        ):
            score -= 1.0

        creativity = context.creativity_level or 3
        if creativity >= 4:
            principles.append("Boldness preference")
            score += 0.4
        else:
            principles.append("Comfort preference")
            score += 0.3

        score, principles, notes = apply_goal_effects_to_personalization(
            candidate=candidate,
            goal_profile=context.goal_profile,
            base_score=score,
            principles=principles,
            notes=notes,
        )

        return score, confidence, principles, notes

    @staticmethod
    def _preference_note(message: str, signal: PreferenceSignal) -> str:
        return f"This outfit ranked higher because {message} (confidence {signal.confidence:.0%})."

    @staticmethod
    def _color_matches(colors: list[str], target: str) -> bool:
        normalized = target.lower()
        return any(normalized in color or color in normalized for color in colors)

    @staticmethod
    def _style_matches(styles: list[str], target: str) -> bool:
        normalized = target.lower().replace("_", " ")
        return any(normalized in style or style in normalized for style in styles)

    @staticmethod
    def _candidate_shoe_category(candidate: OutfitCandidateBrief) -> str | None:
        for item in candidate.items:
            bucket = engine_bucket(item.get("category", ""), item.get("name", ""))
            if bucket != "shoe":
                continue
            haystack = f"{item.get('name', '')} {item.get('category', '')}".lower()
            for hint in ("loafer", "heel", "sneaker", "boot", "flat"):
                if hint in haystack:
                    if hint == "loafer":
                        return "loafers"
                    if hint == "heel":
                        return "heels"
                    if hint == "sneaker":
                        return "sneakers"
                    if hint == "boot":
                        return "boots"
                    if hint == "flat":
                        return "flats"
            return "shoes"
        return None
