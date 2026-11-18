"""Tests for hybrid outfit fashion intelligence engine."""

from uuid import UUID

from app.ai.fashion_intelligence.engine import OutfitFashionIntelligenceEngine
from app.ai.fashion_intelligence.registry import FashionEvaluatorRegistry
from app.ai.fashion_intelligence.weights import WeightEngine, WeightProfile
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.schemas.wardrobe_context import UserPreferencesContext, WardrobeContext, WardrobeSummary
from app.ai.schemas.intent import AdelleIntent


def _candidate(index: int, *, colors: tuple[str, ...]) -> OutfitCandidateBrief:
    items = []
    item_ids = []
    for idx, color in enumerate(colors):
        item_id = UUID(f"bbbbbbb{index + 1}-bbbb-4bbb-8bbb-bbbbbbbbbb{idx + 1:02d}")
        item_ids.append(item_id)
        items.append(
            {
                "id": str(item_id),
                "name": f"Item {idx}",
                "category": "Top" if idx == 0 else "Trousers" if idx == 1 else "Loafers",
                "color": color,
                "material": "wool" if color in {"navy", "cream"} else "leather",
                "style": "quiet luxury",
                "season": "autumn",
            }
        )
    return OutfitCandidateBrief(
        candidate_index=index,
        item_ids=item_ids,
        engine_score=0.7,
        items=items,
        rationale_tags=["classic_combination"],
    )


class TestOutfitFashionIntelligenceEngine:
    """Deterministic fashion evaluation reports."""

    def test_produces_report_for_each_candidate(self) -> None:
        engine = OutfitFashionIntelligenceEngine()
        context = engine.build_context(
            user_message="Office outfit",
            occasion="work",
            season="autumn",
            style="quiet_luxury",
            creativity_level=3,
            wardrobe_context=WardrobeContext(
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                user_preferences=UserPreferencesContext(favorite_colors=["navy"]),
                wardrobe_summary=WardrobeSummary(total_items=3),
            ),
        )
        candidates = [
            _candidate(0, colors=("navy", "cream", "brown")),
            _candidate(1, colors=("red", "orange", "yellow")),
        ]
        reports = engine.evaluate_candidates(candidates=candidates, context=context)
        assert len(reports) == 2
        assert all(0.0 <= report.overall_score <= 10.0 for report in reports)
        assert reports[0].overall_score >= reports[1].overall_score
        assert reports[0].dimension_scores.color_harmony > 0
        assert reports[0].dimension_scores.style > 0
        assert reports[0].module_results

    def test_weight_engine_uses_wedding_profile(self) -> None:
        engine = WeightEngine()
        profile = engine.resolve_profile("wedding")
        assert profile.profile_id == "wedding"
        assert profile.weights["occasion"] == 0.35

    def test_weight_engine_adjusts_for_bold_preferences(self) -> None:
        engine = WeightEngine()
        conservative = engine.resolve_profile("wedding", style="classic", creativity_level=2)
        bold = engine.resolve_profile("wedding", style="bold", creativity_level=5)
        assert bold.weights["color_harmony"] > conservative.weights["color_harmony"]
        assert bold.profile_id != conservative.profile_id
        assert bold.weights["style"] != conservative.weights["style"]

    def test_weight_engine_boosts_personalization_when_signals_exist(self) -> None:
        engine = WeightEngine()
        baseline = engine.resolve_profile("casual")
        personalized = engine.resolve_profile("casual", preference_signal_strength=0.75)
        assert personalized.weights["personalization"] > baseline.weights["personalization"]

    def test_registry_supports_new_evaluator(self) -> None:
        from app.ai.fashion_intelligence.evaluators._utils import build_result
        from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext

        class TrendEvaluator:
            module_id = "trend_knowledge"
            name = "Trend Knowledge"
            dimension_key = "style"

            def evaluate(self, candidate, context: CandidateEvaluationContext):
                return build_result(
                    module_id=self.module_id,
                    name=self.name,
                    score=8.0,
                    confidence=0.6,
                    principles=["Contemporary edge"],
                    explanation="Trend-aware styling signal.",
                )

        registry = FashionEvaluatorRegistry(evaluators=())
        registry.register_evaluator(TrendEvaluator())
        engine = OutfitFashionIntelligenceEngine(evaluator_registry=registry)
        context = engine.build_context(user_message="Editorial look", occasion="party", season="summer", style="editorial", creativity_level=4)
        reports = engine.evaluate_candidates(
            candidates=[_candidate(0, colors=("black", "white", "silver"))],
            context=context,
        )
        assert any(result.module_id == "trend_knowledge" for result in reports[0].module_results)

    def test_custom_weight_profile_is_configurable(self) -> None:
        weights = WeightEngine()
        weights.register_profile(
            WeightProfile(
                profile_id="custom",
                weights={"color_harmony": 0.5, "style": 0.5},
            )
        )
        assert "custom" in WeightEngine.list_profiles()
