"""Style profile compatibility evaluation."""

from __future__ import annotations

from app.ai.intelligence.schemas import CreativityLevel, ScoreDimension
from app.ai.style_knowledge.provider import StyleKnowledgeProvider
from app.ai.style_knowledge.schemas import StyleProfile


class StyleProfileEvaluator:
    """Evaluate wardrobe signals against structured style profiles."""

    def __init__(self, style_knowledge_provider: StyleKnowledgeProvider) -> None:
        self._provider = style_knowledge_provider

    def resolve_profile(self, requested_style: str | None) -> StyleProfile | None:
        if requested_style is None:
            return None
        normalized = requested_style.strip().lower().replace(" ", "_")
        profile = self._provider.get_style_profile(normalized)
        if profile is not None:
            return profile
        for candidate in self._provider.get_style_profiles():
            if normalized in {alias.replace(" ", "_") for alias in candidate.aliases}:
                return candidate
            if normalized == candidate.name.lower().replace(" ", "_"):
                return candidate
        return None

    def evaluate(
        self,
        *,
        profile: StyleProfile | None,
        colors: list[str],
        categories: list[str],
        creativity_level: CreativityLevel,
    ) -> ScoreDimension:
        if profile is None:
            return ScoreDimension(
                score=6.0,
                confidence=0.4,
                missing_data=["requested_style_profile"],
                reasons=["No explicit style profile was resolved for this request."],
            )

        reasons: list[str] = []
        applied_rules: list[str] = []
        warnings: list[str] = []
        score = 6.0

        preferred_colors = {color.lower() for color in profile.preferred_colors}
        color_overlap = [color for color in colors if color in preferred_colors or any(pref in color for pref in preferred_colors)]
        if color_overlap:
            score += min(2.0, len(color_overlap) * 0.75)
            applied_rules.append("style_palette_overlap")
            reasons.append(f"Colors align with {profile.name}: {', '.join(color_overlap[:4])}.")

        preferred_categories = {category.lower() for category in profile.preferred_categories}
        category_overlap = [
            category
            for category in categories
            if any(pref in category.lower() for pref in preferred_categories)
        ]
        if category_overlap:
            score += min(1.5, len(category_overlap) * 0.5)
            applied_rules.append("style_category_overlap")
            reasons.append(
                f"Garment categories support {profile.name}: {', '.join(category_overlap[:4])}."
            )

        if (
            creativity_level.value < profile.acceptable_creativity_min
            or creativity_level.value > profile.acceptable_creativity_max
        ):
            score -= 1.0
            applied_rules.append("creativity_profile_mismatch")
            warnings.append(
                f"{profile.name} typically reads best between creativity levels "
                f"{profile.acceptable_creativity_min} and {profile.acceptable_creativity_max}."
            )

        score = max(0.0, min(10.0, score))
        return ScoreDimension(
            score=round(score, 2),
            confidence=0.75 if profile else 0.4,
            reasons=reasons or [f"Evaluated against {profile.name} profile cues."],
            applied_rules=applied_rules,
            warnings=warnings,
        )

    def detect_conflicts(
        self,
        *,
        profile: StyleProfile | None,
        categories: list[str],
        tags: list[str],
    ) -> list[str]:
        if profile is None:
            return []
        conflicts: list[str] = []
        blob = " ".join(categories + tags).lower()
        for conflict_id in profile.style_conflicts:
            conflict_profile = self._provider.get_style_profile(conflict_id)
            if conflict_profile is None:
                continue
            for category in conflict_profile.preferred_categories:
                if category.lower() in blob:
                    conflicts.append(
                        f"{profile.name} may conflict with {conflict_profile.name} signal: {category}."
                    )
        return conflicts
