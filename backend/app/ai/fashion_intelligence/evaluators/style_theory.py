"""Style theory evaluator."""

from __future__ import annotations

from app.ai.fashion_intelligence.evaluators._utils import (
    build_result,
    item_categories,
    item_colors,
    item_materials,
    item_styles,
    occasion_requested,
    style_profiles_from_context,
    style_requested,
)
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.fashion_knowledge.style_ontology import evaluate_archetype_alignment
from app.ai.recommendation.style_profile_fit import score_brief_item_style_fit
from app.ai.style_knowledge.style_registry import get_style_profile

_STYLE_ALIASES: dict[str, tuple[str, ...]] = {
    "quiet luxury": ("quiet luxury", "old money", "classic"),
    "old money": ("old money", "quiet luxury", "classic"),
    "minimalist": ("minimalist", "minimal", "modern"),
    "parisian chic": ("parisian chic", "classic", "romantic"),
    "smart casual": ("smart casual", "business", "classic"),
    "business": ("business", "smart casual", "classic"),
    "streetwear": ("streetwear", "modern", "bold"),
    "editorial": ("editorial", "bold", "modern"),
    "boho": ("boho", "bohemian", "romantic"),
}


class StyleTheoryEvaluator:
    module_id = "style_theory"
    name = "Style Theory"
    dimension_key = "style"

    def evaluate(
        self,
        candidate: OutfitCandidateBrief,
        context: CandidateEvaluationContext,
    ):
        requested = style_requested(context)
        styles = item_styles(candidate)
        colors = item_colors(candidate)
        categories = item_categories(candidate)
        materials = item_materials(candidate)
        principles: list[str] = []
        score = 5.5
        confidence = 0.55

        profile = get_style_profile(requested) if requested else None
        archetype_alignment = evaluate_archetype_alignment(
            style=requested,
            colors=tuple(colors),
            categories=tuple(categories),
            materials=tuple(materials),
            occasion=occasion_requested(context),
        )
        item_count = max(len(candidate.items), 1)
        strong_matches = 0
        weak_matches = 0
        mismatched_items: list[str] = []

        if archetype_alignment is not None:
            principles.extend(archetype_alignment.applied_rules)
            score += archetype_alignment.score_adjustment
            confidence = max(confidence, 0.78)

        if requested and profile is not None:
            for item_data in candidate.items:
                item_name = str(item_data.get("name") or "piece")
                fit = score_brief_item_style_fit(item_data, requested)
                if fit.score >= 2.0:
                    strong_matches += 1
                    principles.extend(fit.matched_cues[:2])
                elif fit.score > 0:
                    weak_matches += 1
                elif fit.mismatched_cues:
                    mismatched_items.append(item_name)

            coverage = strong_matches / item_count
            if coverage >= 0.75:
                if archetype_alignment is None:
                    principles.append(profile.name)
                score += 3.0
            elif coverage >= 0.5:
                if archetype_alignment is None:
                    principles.append("Style consistency")
                score += 1.75
            elif strong_matches:
                if archetype_alignment is None:
                    principles.append("Partial style alignment")
                score += 0.75
            else:
                if archetype_alignment is None:
                    principles.append("Weak style alignment")
                score -= 2.0

            if weak_matches and not strong_matches:
                score -= 1.0
            if mismatched_items:
                score -= min(1.5, 0.5 * len(mismatched_items))
                principles.append(f"Off-style pieces: {', '.join(mismatched_items[:2])}")

            confidence = 0.82
        elif requested:
            aliases = _STYLE_ALIASES.get(requested, (requested,))
            matches = sum(1 for style in styles if any(alias in style for alias in aliases))
            classified = len(styles)
            if classified and matches == classified:
                if archetype_alignment is None:
                    principles.append(requested.title())
                score += 2.8
                confidence = 0.72
            elif matches:
                if archetype_alignment is None:
                    principles.append("Style consistency")
                score += 1.5
                confidence = 0.65
            elif styles:
                principles.append("Mixed style penalty")
                score -= 1.5
                confidence = 0.6
            else:
                principles.append("Missing style metadata")
                score -= 1.25
                confidence = 0.45
        elif styles:
            unique = set(styles)
            if len(unique) == 1:
                principles.append("Consistent style direction")
                score += 1.5
            else:
                principles.append("Mixed style penalty")
                score -= 0.5

        for knowledge_profile in style_profiles_from_context(context):
            normalized_requested = requested.replace("_", " ") if requested else ""
            if normalized_requested and normalized_requested not in {
                knowledge_profile.id.replace("_", " "),
                knowledge_profile.name.lower(),
            }:
                continue
            color_overlap = sum(
                1
                for color in colors
                if any(token in color for token in [entry.lower() for entry in knowledge_profile.typical_colors])
            )
            if color_overlap and archetype_alignment is None:
                score += min(1.0, color_overlap * 0.4)
                principles.append(f"{knowledge_profile.name} palette")
            if knowledge_profile.core_principles and archetype_alignment is None:
                principles.append(knowledge_profile.core_principles[0])

        if profile is not None:
            for material in profile.preferred_materials:
                if any(material.lower() in entry for entry in materials):
                    score += 0.6
                    if archetype_alignment is None:
                        principles.append(f"{profile.name} texture")
                    break
            category_blob = " ".join(categories)
            if any(category.lower() in category_blob for category in profile.preferred_categories):
                score += 0.8

        if occasion_requested(context) in {"wedding", "formal event"} and any(
            "elegant" in style or "classic" in style for style in styles
        ):
            if archetype_alignment is None:
                principles.append("Occasion-appropriate polish")
            score += 0.8

        deduped_principles: list[str] = []
        for principle in principles:
            if principle not in deduped_principles:
                deduped_principles.append(principle)

        return build_result(
            module_id=self.module_id,
            name=self.name,
            score=score,
            confidence=confidence,
            principles=deduped_principles or ["Style consistency"],
            explanation=(
                "Style direction is evaluated against formal archetype rules "
                "and request alignment."
            ),
        )
