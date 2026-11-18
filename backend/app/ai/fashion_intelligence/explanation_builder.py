"""Build structured outfit explanations from fashion intelligence evaluation reports."""

from __future__ import annotations

from uuid import UUID

from app.ai.fashion_intelligence.explanation_schemas import (
    DecisionTrace,
    OutfitExplanation,
    RejectedAlternative,
    SelectedGarmentExplanation,
)
from app.ai.fashion_intelligence.ranking import OutfitQualityRanker, RankedOutfitCandidate
from app.ai.fashion_intelligence.schemas import (
    DimensionScores,
    FashionEvaluationReport,
    ModuleEvaluationResult,
)
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.engine_buckets import engine_bucket

_LOW_DIMENSION_THRESHOLD = 6.0
_MAX_REJECTED_ALTERNATIVES = 3
_MAX_NARRATIVE_SEEDS = 6

_MODULE_STYLE_NOTES = frozenset({"style_theory", "outfit_balance"})
_MODULE_OCCASION_NOTES = frozenset({"occasion", "season"})
_MODULE_LAYERING_NOTES = frozenset({"proportion"})
_MODULE_TEXTURE_NOTES = frozenset({"texture"})
_MODULE_PREFERENCE_NOTES = frozenset({"user_preference"})
_MODULE_WARDROBE_NOTES = frozenset({"versatility"})
_MODULE_COLOR_NOTES = frozenset({"color_theory"})

_BUCKET_PRIMARY_MODULES: dict[str, tuple[str, ...]] = {
    "dress": ("color_theory", "style_theory", "occasion"),
    "top": ("color_theory", "style_theory", "proportion"),
    "bottom": ("proportion", "color_theory", "style_theory"),
    "shoe": ("occasion", "color_theory", "style_theory"),
    "outer": ("proportion", "texture", "occasion"),
    "bag": ("outfit_balance", "color_theory", "style_theory"),
    "belt": ("style_theory", "outfit_balance"),
    "scarf": ("texture", "color_theory"),
    "jewelry": ("style_theory", "outfit_balance"),
    "hat": ("occasion", "style_theory"),
    "watch": ("style_theory", "outfit_balance"),
    "sunglasses": ("occasion", "style_theory"),
    "other": ("style_theory", "color_theory"),
}

_DIMENSION_LABELS: dict[str, str] = {
    "color_harmony": "color harmony",
    "style": "style alignment",
    "texture": "texture coordination",
    "composition": "silhouette composition",
    "occasion": "occasion fit",
    "season": "seasonal suitability",
    "versatility": "wardrobe versatility",
    "balance": "outfit balance",
    "personalization": "personal preference fit",
}


class OutfitExplanationBuilder:
    """Derive a grounded outfit explanation from evaluator outputs."""

    def __init__(self, *, ranker: OutfitQualityRanker | None = None) -> None:
        self._ranker = ranker or OutfitQualityRanker()

    def build(
        self,
        *,
        selected_index: int,
        candidates: list[OutfitCandidate],
        briefs: list[OutfitCandidateBrief],
        evaluation_reports: list[FashionEvaluationReport],
        selected_items: list[dict[str, str]],
        style_profile_name: str | None = None,
        style_profile_id: str | None = None,
        color_relationship: str | None = None,
        compromise_reasons: tuple[str, ...] = (),
    ) -> OutfitExplanation | None:
        """Build a structured explanation for the winning candidate."""
        if not evaluation_reports or not candidates:
            return None

        bounded_index = min(max(selected_index, 0), len(candidates) - 1)
        winner_report = next(
            (
                report
                for report in evaluation_reports
                if report.candidate_index == bounded_index
            ),
            None,
        )
        if winner_report is None:
            return None

        winner_brief = next(
            (brief for brief in briefs if brief.candidate_index == bounded_index),
            briefs[bounded_index] if bounded_index < len(briefs) else None,
        )
        ranked = self._ranker.rank(
            candidates=candidates,
            evaluation_reports=evaluation_reports,
        )
        winner_rank = next(
            (entry for entry in ranked if entry.candidate_index == bounded_index),
            None,
        )
        module_map = {result.module_id: result for result in winner_report.module_results}

        selected_garments = self._build_selected_garments(
            selected_items=selected_items,
            module_map=module_map,
        )
        color_notes, style_notes, occasion_notes, layering_notes, texture_notes, preference_notes, wardrobe_notes, goal_notes = (
            self._collect_module_notes(module_map=module_map)
        )
        compromises = self._collect_compromises(
            winner_report=winner_report,
            winner_brief=winner_brief,
            compromise_reasons=compromise_reasons,
        )
        rejected_alternatives = self._build_rejected_alternatives(
            winner_index=bounded_index,
            winner_report=winner_report,
            ranked=ranked,
            briefs=briefs,
            evaluation_reports=evaluation_reports,
        )
        narrative_seeds = self._build_narrative_seeds(
            selected_garments=selected_garments,
            module_map=module_map,
            color_relationship=color_relationship,
            style_notes=style_notes,
            occasion_notes=occasion_notes,
            texture_notes=texture_notes,
            layering_notes=layering_notes,
            preference_notes=preference_notes,
            wardrobe_notes=wardrobe_notes,
            goal_notes=goal_notes,
        )
        decision_trace = self._build_decision_trace(
            selected_index=bounded_index,
            winner_report=winner_report,
            ranked=ranked,
            candidates=candidates,
        )
        applied_principles = self._dedupe_strings(
            principle.principle for principle in winner_report.applied_principles
        )

        return OutfitExplanation(
            selected_garments=selected_garments,
            applied_fashion_principles=applied_principles,
            dimension_scores=winner_report.dimension_scores,
            quality_score=winner_rank.quality_score if winner_rank is not None else None,
            intelligence_score=winner_rank.intelligence_score if winner_rank is not None else None,
            engine_score=winner_rank.engine_score if winner_rank is not None else None,
            weight_profile=winner_report.weight_profile,
            style_profile_name=style_profile_name or style_profile_id,
            color_harmony_notes=color_notes,
            style_notes=style_notes,
            occasion_notes=occasion_notes,
            layering_notes=layering_notes,
            texture_notes=texture_notes,
            preference_notes=preference_notes,
            wardrobe_notes=wardrobe_notes,
            goal_notes=goal_notes,
            compromises=compromises,
            rejected_alternatives=rejected_alternatives,
            narrative_seeds=narrative_seeds,
            decision_trace=decision_trace,
        )

    def _build_selected_garments(
        self,
        *,
        selected_items: list[dict[str, str]],
        module_map: dict[str, ModuleEvaluationResult],
    ) -> list[SelectedGarmentExplanation]:
        garments: list[SelectedGarmentExplanation] = []
        for item in selected_items:
            item_id = item.get("id") or item.get("item_id") or ""
            name = item.get("name", "").strip()
            category = item.get("category", "").strip()
            bucket = engine_bucket(category, name)
            modules = _BUCKET_PRIMARY_MODULES.get(bucket, ("style_theory", "color_theory"))
            reasons: list[str] = []
            applied_modules: list[str] = []
            for module_id in modules:
                result = module_map.get(module_id)
                if result is None:
                    continue
                applied_modules.append(module_id)
                fragment = self._module_reason_fragment(result)
                if fragment and fragment not in reasons:
                    reasons.append(fragment)
                if len(reasons) >= 2:
                    break
            garments.append(
                SelectedGarmentExplanation(
                    item_id=UUID(str(item_id)) if item_id else UUID(int=0),
                    item_name=name,
                    category=category,
                    bucket=bucket,
                    reasons=reasons,
                    applied_modules=applied_modules,
                )
            )
        return garments

    @staticmethod
    def _collect_module_notes(
        *,
        module_map: dict[str, ModuleEvaluationResult],
    ) -> tuple[list[str], list[str], list[str], list[str], list[str], list[str], list[str], list[str]]:
        color_notes: list[str] = []
        style_notes: list[str] = []
        occasion_notes: list[str] = []
        layering_notes: list[str] = []
        texture_notes: list[str] = []
        preference_notes: list[str] = []
        wardrobe_notes: list[str] = []
        goal_notes: list[str] = []

        for module_id, result in module_map.items():
            if not result.explanation:
                continue
            if module_id in _MODULE_COLOR_NOTES:
                color_notes.append(result.explanation)
            elif module_id in _MODULE_STYLE_NOTES:
                style_notes.append(result.explanation)
            elif module_id in _MODULE_OCCASION_NOTES:
                occasion_notes.append(result.explanation)
            elif module_id in _MODULE_LAYERING_NOTES:
                layering_notes.append(result.explanation)
            elif module_id in _MODULE_TEXTURE_NOTES:
                texture_notes.append(result.explanation)
            elif module_id in _MODULE_PREFERENCE_NOTES:
                preference_notes.append(result.explanation)
            elif module_id in _MODULE_WARDROBE_NOTES:
                wardrobe_notes.append(result.explanation)
                for note in result.explanation.split("."):
                    stripped = note.strip()
                    if stripped and (
                        "goal" in stripped.lower()
                        or "capsule" in stripped.lower()
                        or "travel" in stripped.lower()
                        or "shopping" in stripped.lower()
                        or "professional" in stripped.lower()
                        or "taller" in stripped.lower()
                    ):
                        goal_notes.append(stripped + ".")

        for module_id, result in module_map.items():
            for principle in result.applied_principles:
                text = principle.principle.strip()
                if not text:
                    continue
                if module_id in _MODULE_COLOR_NOTES and text not in color_notes:
                    color_notes.append(text)
                elif module_id in _MODULE_STYLE_NOTES and text not in style_notes:
                    style_notes.append(text)
                elif module_id in _MODULE_OCCASION_NOTES and text not in occasion_notes:
                    occasion_notes.append(text)
                elif module_id in _MODULE_LAYERING_NOTES and text not in layering_notes:
                    layering_notes.append(text)
                elif module_id in _MODULE_TEXTURE_NOTES and text not in texture_notes:
                    texture_notes.append(text)
                elif module_id in _MODULE_PREFERENCE_NOTES and text not in preference_notes:
                    preference_notes.append(text)
                    if (
                        "goal" in text.lower()
                        or "professional" in text.lower()
                        or "taller" in text.lower()
                    ):
                        goal_notes.append(text)
                elif module_id in _MODULE_WARDROBE_NOTES and text not in wardrobe_notes:
                    wardrobe_notes.append(text)

        return (
            color_notes,
            style_notes,
            occasion_notes,
            layering_notes,
            texture_notes,
            preference_notes,
            wardrobe_notes,
            goal_notes,
        )

    @staticmethod
    def _collect_compromises(
        *,
        winner_report: FashionEvaluationReport,
        winner_brief: OutfitCandidateBrief | None,
        compromise_reasons: tuple[str, ...],
    ) -> list[str]:
        compromises = list(compromise_reasons)
        if winner_brief is not None:
            for tag in winner_brief.rationale_tags:
                normalized = tag.strip()
                if normalized and "compromise" in normalized.lower() and normalized not in compromises:
                    compromises.append(normalized)

        for field_name, value in winner_report.dimension_scores.model_dump().items():
            if value >= _LOW_DIMENSION_THRESHOLD:
                continue
            label = _DIMENSION_LABELS.get(field_name, field_name.replace("_", " "))
            note = f"Lower {label} score ({value:.1f}/10) required a trade-off."
            if note not in compromises:
                compromises.append(note)
        return compromises

    def _build_rejected_alternatives(
        self,
        *,
        winner_index: int,
        winner_report: FashionEvaluationReport,
        ranked: list[RankedOutfitCandidate],
        briefs: list[OutfitCandidateBrief],
        evaluation_reports: list[FashionEvaluationReport],
    ) -> list[RejectedAlternative]:
        reports_by_index = {report.candidate_index: report for report in evaluation_reports}
        briefs_by_index = {brief.candidate_index: brief for brief in briefs}
        winner_quality = next(
            (entry.quality_score for entry in ranked if entry.candidate_index == winner_index),
            0.0,
        )
        rejected: list[RejectedAlternative] = []

        for entry in ranked:
            if entry.candidate_index == winner_index:
                continue
            if len(rejected) >= _MAX_REJECTED_ALTERNATIVES:
                break
            report = reports_by_index.get(entry.candidate_index)
            brief = briefs_by_index.get(entry.candidate_index)
            if report is None:
                continue
            item_names = [
                item.get("name", "").strip()
                for item in (brief.items if brief is not None else [])
                if item.get("name", "").strip()
            ]
            reason = self._rejection_reason(
                winner_report=winner_report,
                loser_report=report,
                quality_gap=round(winner_quality - entry.quality_score, 2),
            )
            rejected.append(
                RejectedAlternative(
                    candidate_index=entry.candidate_index,
                    item_names=item_names,
                    reason=reason,
                    quality_score=entry.quality_score,
                    intelligence_score=entry.intelligence_score,
                )
            )
        return rejected

    @staticmethod
    def _rejection_reason(
        *,
        winner_report: FashionEvaluationReport,
        loser_report: FashionEvaluationReport,
        quality_gap: float,
    ) -> str:
        winner_dims = winner_report.dimension_scores.model_dump()
        loser_dims = loser_report.dimension_scores.model_dump()
        weakest_gap = 0.0
        weakest_label = "overall styling quality"
        weakest_field = ""
        for field_name, winner_value in winner_dims.items():
            loser_value = loser_dims.get(field_name, 0.0)
            gap = winner_value - loser_value
            if gap > weakest_gap:
                weakest_gap = gap
                weakest_field = field_name
                weakest_label = _DIMENSION_LABELS.get(field_name, field_name.replace("_", " "))
        if weakest_gap >= 0.75 and weakest_field:
            return (
                f"Lower {weakest_label} "
                f"({loser_dims.get(weakest_field, 0.0):.1f} vs {winner_dims.get(weakest_field, 0.0):.1f})."
            )
        if quality_gap > 0:
            return f"Lower composite quality score by {quality_gap:.2f}."
        return "Lower overall fashion intelligence score."

    def _build_narrative_seeds(
        self,
        *,
        selected_garments: list[SelectedGarmentExplanation],
        module_map: dict[str, ModuleEvaluationResult],
        color_relationship: str | None,
        style_notes: list[str],
        occasion_notes: list[str],
        texture_notes: list[str],
        layering_notes: list[str],
        preference_notes: list[str],
        wardrobe_notes: list[str],
        goal_notes: list[str],
    ) -> list[str]:
        seeds: list[str] = []
        for garment in selected_garments:
            modules = _BUCKET_PRIMARY_MODULES.get(garment.bucket, ("style_theory",))
            for module_id in modules:
                result = module_map.get(module_id)
                if result is None:
                    continue
                seed = self._narrative_seed_for_garment(
                    item_name=garment.item_name,
                    bucket=garment.bucket,
                    module_result=result,
                    color_relationship=color_relationship,
                )
                if seed and seed not in seeds:
                    seeds.append(seed)
                    break
            if len(seeds) >= _MAX_NARRATIVE_SEEDS:
                break

        if not seeds:
            seeds.extend(self._fallback_seeds(module_map=module_map, color_relationship=color_relationship))
        if not seeds and goal_notes:
            seeds.append(goal_notes[0].rstrip(".") + ".")
        if not seeds and wardrobe_notes:
            seeds.append(wardrobe_notes[0].rstrip(".") + ".")
        if not seeds and preference_notes:
            seeds.append(preference_notes[0].rstrip(".") + ".")
        if not seeds and style_notes:
            seeds.append(style_notes[0].rstrip(".") + ".")
        if not seeds and occasion_notes:
            seeds.append(occasion_notes[0].rstrip(".") + ".")
        if not seeds and texture_notes:
            seeds.append(texture_notes[0].rstrip(".") + ".")
        if not seeds and layering_notes:
            seeds.append(layering_notes[0].rstrip(".") + ".")
        if not seeds:
            seeds.append("The selected pieces work together as a coherent look.")
        return seeds[:_MAX_NARRATIVE_SEEDS]

    def _build_decision_trace(
        self,
        *,
        selected_index: int,
        winner_report: FashionEvaluationReport,
        ranked: list[RankedOutfitCandidate],
        candidates: list[OutfitCandidate],
    ) -> DecisionTrace:
        winner_rank = next(
            (entry for entry in ranked if entry.candidate_index == selected_index),
            None,
        )
        runner_up = next(
            (entry for entry in ranked if entry.candidate_index != selected_index),
            None,
        )
        knowledge_modules = sorted(
            {
                result.module_id
                for report in [winner_report]
                for result in report.module_results
            }
        )
        return DecisionTrace(
            winning_candidate_index=selected_index,
            winning_quality_score=winner_rank.quality_score if winner_rank is not None else None,
            runner_up_candidate_index=(
                runner_up.candidate_index if runner_up is not None else None
            ),
            runner_up_quality_score=runner_up.quality_score if runner_up is not None else None,
            applied_weight_profile=winner_report.weight_profile,
            knowledge_modules_used=knowledge_modules,
            candidates_evaluated=len(candidates),
            intelligence_weight=OutfitQualityRanker.INTELLIGENCE_WEIGHT,
            engine_weight=OutfitQualityRanker.ENGINE_WEIGHT,
            personalization_dimension_score=winner_report.dimension_scores.personalization,
        )

    def _narrative_seed_for_garment(
        self,
        *,
        item_name: str,
        bucket: str,
        module_result: ModuleEvaluationResult,
        color_relationship: str | None,
    ) -> str:
        display_name = item_name.strip() or bucket.replace("_", " ")
        principle = (
            module_result.applied_principles[0].principle
            if module_result.applied_principles
            else ""
        ).strip()
        explanation = module_result.explanation.strip().lower()
        combined = f"{principle} {explanation}".lower()

        if module_result.module_id == "color_theory":
            detail = color_relationship or principle or "color harmony"
            if "contrast" in combined:
                return f"The {display_name} soften the contrast in the palette."
            return f"The {display_name} balance the {detail.lower()} palette."

        if module_result.module_id == "occasion":
            if "formal" in combined:
                return f"The {display_name} improve formality for the occasion."
            return f"The {display_name} suit the occasion requirements."

        if module_result.module_id == "proportion":
            if bucket == "outer":
                return f"The {display_name} refine the silhouette proportions."
            return f"The {display_name} improve silhouette balance."

        if module_result.module_id == "texture":
            return f"The {display_name} add considered texture contrast."

        if module_result.module_id == "outfit_balance":
            return f"The {display_name} balance the overall look."

        if module_result.module_id == "style_theory" and principle:
            if "structured" in combined or bucket == "outer":
                return f"The {display_name} improve formality."
            return f"The {display_name} support the {principle.lower()} direction."

        if principle:
            return f"The {display_name} support {principle.lower()}."
        if module_result.explanation:
            return module_result.explanation.rstrip(".") + "."
        return ""

    @staticmethod
    def _fallback_seeds(
        *,
        module_map: dict[str, ModuleEvaluationResult],
        color_relationship: str | None,
    ) -> list[str]:
        seeds: list[str] = []
        color_result = module_map.get("color_theory")
        if color_result is not None:
            detail = color_relationship or "the palette"
            seeds.append(f"The combination follows {detail.lower()} color harmony.")
        style_result = module_map.get("style_theory")
        if style_result is not None and style_result.applied_principles:
            seeds.append(
                f"The look reflects {style_result.applied_principles[0].principle.lower()} styling."
            )
        return seeds

    @staticmethod
    def _module_reason_fragment(result: ModuleEvaluationResult) -> str:
        if result.applied_principles:
            return result.applied_principles[0].principle
        if result.explanation:
            return result.explanation
        return ""

    @staticmethod
    def _dedupe_strings(values: object) -> list[str]:
        seen: set[str] = set()
        ordered: list[str] = []
        for value in values:
            text = str(value).strip()
            if not text or text in seen:
                continue
            seen.add(text)
            ordered.append(text)
        return ordered
