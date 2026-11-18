"""Tests for deterministic wardrobe intelligence and goal-oriented styling."""

from uuid import uuid4

from app.ai.fashion_intelligence.evaluators.user_preference import UserPreferenceEvaluator
from app.ai.fashion_intelligence.evaluators.versatility import VersatilityEvaluator
from app.ai.fashion_intelligence.explanation_builder import OutfitExplanationBuilder
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.wardrobe_index.schemas import IndexedGarment, WardrobeIndex
from app.ai.wardrobe_intelligence.schemas import (
    GoalProfile,
    WardrobeGoalType,
    extract_goal_from_message,
)
from app.ai.wardrobe_intelligence.service import WardrobeIntelligenceService


def _item(
    *,
    name: str,
    category: str,
    color: str | None = None,
    season: str | None = None,
    occasion: str | None = None,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=uuid4(),
        name=name,
        category=category,
        color=color,
        season=season,
        occasion=occasion,
    )


def _index(*items: WardrobeItemContext) -> WardrobeIndex:
    garments = tuple(
        IndexedGarment(item=item, bucket=_bucket(item.category, item.name))
        for item in items
    )
    return WardrobeIndex(
        user_id=uuid4(),
        version_token="v1",
        garments=garments,
        total_items=len(garments),
    )


def _bucket(category: str, name: str) -> str:
    from app.ai.recommendation.engine_buckets import engine_bucket

    return engine_bucket(category, name)


class TestWardrobeIntelligenceService:
    """Wardrobe analysis is deterministic and index-backed."""

    def test_analyzes_category_and_color_distribution(self) -> None:
        service = WardrobeIntelligenceService()
        analysis = service.analyze(
            _index(
                _item(name="White Shirt", category="tops", color="white"),
                _item(name="Black Shirt", category="tops", color="black"),
                _item(name="Black Shirt 2", category="tops", color="black"),
                _item(name="Navy Trousers", category="pants", color="navy"),
                _item(name="Black Trousers", category="pants", color="black"),
            )
        )

        assert analysis.total_items == 5
        assert analysis.category_distribution
        assert any(entry.bucket == "top" for entry in analysis.category_distribution)
        assert analysis.color_insights
        assert any("black" in insight.observation.lower() for insight in analysis.color_insights)

    def test_detects_gaps_and_shopping_priorities(self) -> None:
        service = WardrobeIntelligenceService()
        analysis = service.analyze(
            _index(
                _item(name="White Shirt", category="tops", color="white"),
                _item(name="Blue Shirt", category="tops", color="blue"),
                _item(name="Navy Trousers", category="pants", color="navy"),
                _item(name="Black Trousers", category="pants", color="black"),
            )
        )

        assert analysis.gaps
        assert analysis.shopping_priorities
        assert any("loafer" in priority.label.lower() for priority in analysis.shopping_priorities)

    def test_detects_underused_garments(self) -> None:
        service = WardrobeIntelligenceService()
        analysis = service.analyze(
            _index(
                _item(name="Statement Skirt", category="skirts", color="red"),
                _item(name="White Shirt", category="tops", color="white"),
                _item(name="Navy Trousers", category="pants", color="navy"),
            )
        )

        assert analysis.underused_opportunities
        assert any("Statement Skirt" in insight.title for insight in analysis.underused_opportunities)


class TestGoalProfile:
    """Goal profiles parse stored preferences and message hints."""

    def test_parses_stored_goals(self) -> None:
        profile = GoalProfile.from_sources(
            stored_preferences={"wardrobe_goals": ["build_capsule_wardrobe", "travel_light"]}
        )
        assert WardrobeGoalType.BUILD_CAPSULE_WARDROBE in profile.active_goals
        assert WardrobeGoalType.TRAVEL_LIGHT in profile.active_goals

    def test_extracts_goal_from_message(self) -> None:
        assert extract_goal_from_message("Help me dress more professionally for work.") == (
            WardrobeGoalType.DRESS_MORE_PROFESSIONALLY
        )


class TestGoalOrientedEvaluators:
    """Goals influence scoring without replacing fashion correctness."""

    def test_capsule_goal_boosts_neutral_outfit(self) -> None:
        evaluator = VersatilityEvaluator()
        candidate = OutfitCandidateBrief(
            candidate_index=0,
            item_ids=[uuid4()],
            engine_score=0.8,
            items=[
                {"name": "Cream Top", "category": "tops", "color": "cream"},
                {"name": "Beige Trousers", "category": "pants", "color": "beige"},
            ],
        )
        context = CandidateEvaluationContext(
            goal_profile=GoalProfile(
                active_goals=[WardrobeGoalType.BUILD_CAPSULE_WARDROBE],
                primary_goal=WardrobeGoalType.BUILD_CAPSULE_WARDROBE,
            )
        )

        result = evaluator.evaluate(candidate, context)

        assert result.score > 7.2
        assert any("capsule" in result.explanation.lower() for _ in [0])

    def test_professional_goal_boosts_blazer_outfit(self) -> None:
        evaluator = UserPreferenceEvaluator()
        candidate = OutfitCandidateBrief(
            candidate_index=0,
            item_ids=[uuid4()],
            engine_score=0.8,
            items=[
                {"name": "Navy Blazer", "category": "outerwear", "color": "navy"},
                {"name": "Black Loafers", "category": "shoes", "color": "black"},
            ],
        )
        context = CandidateEvaluationContext(
            goal_profile=GoalProfile(
                active_goals=[WardrobeGoalType.DRESS_MORE_PROFESSIONALLY],
                primary_goal=WardrobeGoalType.DRESS_MORE_PROFESSIONALLY,
            )
        )

        result = evaluator.evaluate(candidate, context)

        assert result.score > 6.8
        assert "professional" in result.explanation.lower()


class TestWardrobeExplanationIntegration:
    """Wardrobe and goal notes appear in structured explanations."""

    def test_explanation_includes_wardrobe_and_goal_notes(self) -> None:
        from app.ai.fashion_intelligence.evaluators._utils import build_result
        from app.ai.fashion_intelligence.schemas import DimensionScores, FashionEvaluationReport
        from app.ai.recommendation.engine import OutfitCandidate

        builder = OutfitExplanationBuilder()
        report = FashionEvaluationReport(
            candidate_index=0,
            item_ids=[uuid4()],
            engine_score=0.82,
            dimension_scores=DimensionScores(versatility=8.0),
            overall_score=8.0,
            module_results=[
                build_result(
                    module_id="versatility",
                    name="Versatility",
                    score=8.2,
                    confidence=0.85,
                    principles=["Capsule wardrobe goal"],
                    explanation=(
                        "This outfit supports your goal of building a capsule wardrobe "
                        "with neutral, interchangeable pieces."
                    ),
                )
            ],
        )
        explanation = builder.build(
            selected_index=0,
            candidates=[OutfitCandidate(item_ids=(uuid4(),), score=0.82, rationale_tags=())],
            briefs=[
                OutfitCandidateBrief(
                    candidate_index=0,
                    item_ids=[uuid4()],
                    engine_score=0.82,
                    items=[{"name": "Navy Blazer", "category": "outerwear"}],
                )
            ],
            evaluation_reports=[report],
            selected_items=[{"id": str(uuid4()), "name": "Navy Blazer", "category": "outerwear"}],
        )

        assert explanation is not None
        assert explanation.wardrobe_notes
        assert explanation.goal_notes
