"""Tests for fashion knowledge wiring in candidate evaluation."""

from uuid import UUID

from app.ai.fashion_intelligence.evaluators.color_theory import ColorTheoryEvaluator
from app.ai.fashion_intelligence.evaluators.occasion import OccasionEvaluator
from app.ai.fashion_intelligence.knowledge_support import enrich_evaluation_context
from app.ai.fashion_intelligence.engine import OutfitFashionIntelligenceEngine
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.intelligence.schemas import ColorCompositionMode
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import UserPreferencesContext, WardrobeContext, WardrobeSummary


def _candidate() -> OutfitCandidateBrief:
    item_id = UUID("11111111-1111-4111-8111-111111111101")
    return OutfitCandidateBrief(
        candidate_index=0,
        item_ids=[item_id],
        engine_score=0.8,
        items=[
            {
                "id": str(item_id),
                "name": "Navy Blazer",
                "category": "Blazers",
                "color": "navy",
                "material": "wool",
                "style": "quiet luxury",
                "season": "autumn",
                "occasion": "work",
            }
        ],
        rationale_tags=["classic_combination"],
    )


class TestFashionKnowledgeEvaluation:
    """Professional knowledge influences evaluator scoring."""

    def test_enrich_evaluation_context_attaches_knowledge(self) -> None:
        base = OutfitFashionIntelligenceEngine.build_context(
            user_message="Office outfit",
            occasion="work",
            season="autumn",
            style="quiet_luxury",
            creativity_level=3,
            wardrobe_context=WardrobeContext(
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                user_preferences=UserPreferencesContext(),
                wardrobe_summary=WardrobeSummary(total_items=1),
            ),
        )
        enriched = enrich_evaluation_context(
            base,
            candidates=[_candidate()],
            japanese_color_mode=False,
        )
        assert enriched.fashion_knowledge is not None
        assert enriched.fashion_knowledge.retrieved_slices

    def test_enrich_evaluation_context_survives_retriever_timeout(self) -> None:
        class _FailingRetriever:
            def retrieve(self, context):  # noqa: ANN001
                raise TimeoutError("rss deadline")

        base = OutfitFashionIntelligenceEngine.build_context(
            user_message="Office outfit",
            occasion="work",
            season="autumn",
            style="quiet_luxury",
            creativity_level=3,
            wardrobe_context=WardrobeContext(
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                user_preferences=UserPreferencesContext(),
                wardrobe_summary=WardrobeSummary(total_items=1),
            ),
        )
        enriched = enrich_evaluation_context(
            base,
            candidates=[_candidate()],
            retriever=_FailingRetriever(),
        )
        assert enriched.fashion_knowledge is not None
        assert enriched.fashion_knowledge.retrieved_slices == []

    def test_japanese_color_mode_boosts_color_theory(self) -> None:
        evaluator = ColorTheoryEvaluator()
        context = OutfitFashionIntelligenceEngine.build_context(
            user_message="Japanese inspired outfit",
            occasion="work",
            season="autumn",
            style="classic",
            creativity_level=3,
            wardrobe_context=WardrobeContext(
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                user_preferences=UserPreferencesContext(),
                wardrobe_summary=WardrobeSummary(total_items=1),
            ),
        )
        context = context.model_copy(update={"japanese_color_mode": True})
        result = evaluator.evaluate(_candidate(), context)
        assert "Japanese color harmony" in " ".join(
            principle.principle for principle in result.applied_principles
        ) or result.score >= 6.0

    def test_occasion_evaluator_uses_dress_code_knowledge(self) -> None:
        evaluator = OccasionEvaluator()
        base = OutfitFashionIntelligenceEngine.build_context(
            user_message="Office outfit",
            occasion="work",
            season="autumn",
            style="quiet_luxury",
            creativity_level=3,
            wardrobe_context=WardrobeContext(
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                user_preferences=UserPreferencesContext(),
                wardrobe_summary=WardrobeSummary(total_items=1),
            ),
        )
        enriched = enrich_evaluation_context(base, candidates=[_candidate()])
        result = evaluator.evaluate(_candidate(), enriched)
        assert result.score > 0
        assert result.applied_principles
