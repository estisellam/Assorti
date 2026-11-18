"""Tests for deterministic fashion intelligence."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from app.ai.intelligence.color_harmony import ColorHarmonyEvaluator
from app.ai.intelligence.creativity import CreativityLevelResolver, DEFAULT_CREATIVITY_LEVEL
from app.ai.intelligence.engine import FashionIntelligenceEngine
from app.ai.intelligence.schemas import CreativityLevel
from app.ai.intelligence.statement_piece import StatementPieceDetector
from app.ai.intelligence.style_profile import StyleProfileEvaluator
from app.ai.intelligence.texture_matching import TextureMatchingEvaluator
from app.ai.knowledge.loader import FashionKnowledgeLoader
from app.ai.rag.document_ingester import KnowledgeDocumentIngester
from app.ai.rag.schemas import RagCollection
from app.ai.rag.vector_store import LocalVectorStore
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.services.response_validator import ResponseValidator, ValidationContext
from app.ai.style_knowledge.provider import StyleKnowledgeProvider


@pytest.fixture()
def provider() -> StyleKnowledgeProvider:
    return StyleKnowledgeProvider()


@pytest.fixture()
def engine(provider: StyleKnowledgeProvider) -> FashionIntelligenceEngine:
    return FashionIntelligenceEngine(provider)


def test_neutral_anchor_bonus(provider: StyleKnowledgeProvider) -> None:
    evaluator = ColorHarmonyEvaluator()
    score, relationship = evaluator.evaluate(
        ["navy", "white"],
        creativity_level=CreativityLevel.ELEGANT,
    )
    assert "neutral_anchor_bonus" in score.applied_rules
    assert relationship in {"neutral_anchor", "complementary"}
    assert score.score >= 7.0


def test_monochromatic_palette_bonus() -> None:
    evaluator = ColorHarmonyEvaluator()
    score, relationship = evaluator.evaluate(
        ["ivory", "beige", "camel"],
        creativity_level=CreativityLevel.ELEGANT,
    )
    assert "monochromatic_bonus" in score.applied_rules
    assert relationship == "monochromatic"


def test_analogous_palette_bonus() -> None:
    evaluator = ColorHarmonyEvaluator()
    score, relationship = evaluator.evaluate(
        ["blue", "light blue", "turquoise"],
        creativity_level=CreativityLevel.TRENDY,
    )
    assert "analogous_bonus" in score.applied_rules
    assert relationship in {"analogous", "monochromatic"}


def test_complementary_palette_bonus() -> None:
    evaluator = ColorHarmonyEvaluator()
    score, relationship = evaluator.evaluate(
        ["navy", "mustard"],
        creativity_level=CreativityLevel.BOLD,
    )
    assert "complementary_bonus" in score.applied_rules
    assert relationship in {"complementary", "neutral_anchor"}


def test_too_many_dominant_colors_penalty() -> None:
    evaluator = ColorHarmonyEvaluator()
    score, _ = evaluator.evaluate(
        ["red", "orange", "yellow", "green", "blue"],
        creativity_level=CreativityLevel.CONSERVATIVE,
    )
    assert "excessive_dominant_color_penalty" in score.applied_rules
    assert any("dominant color families" in warning for warning in score.warnings)


def test_neon_pastel_conflict_penalty() -> None:
    evaluator = ColorHarmonyEvaluator()
    score, _ = evaluator.evaluate(
        ["neon pink", "powder pink"],
        creativity_level=CreativityLevel.ELEGANT,
    )
    assert "saturation_conflict_penalty" in score.applied_rules


def test_editorial_exception_softens_saturation_penalty() -> None:
    evaluator = ColorHarmonyEvaluator()
    conservative, _ = evaluator.evaluate(
        ["neon pink", "powder pink"],
        creativity_level=CreativityLevel.ELEGANT,
    )
    editorial, _ = evaluator.evaluate(
        ["neon pink", "powder pink"],
        creativity_level=CreativityLevel.EDITORIAL,
    )
    assert editorial.score >= conservative.score


def test_quiet_luxury_profile_compatibility(provider: StyleKnowledgeProvider) -> None:
    evaluator = StyleProfileEvaluator(provider)
    profile = provider.get_style_profile("quiet_luxury")
    assert profile is not None
    score = evaluator.evaluate(
        profile=profile,
        colors=["camel", "ivory", "navy"],
        categories=["blazers", "trousers"],
        creativity_level=CreativityLevel.ELEGANT,
    )
    assert score.score >= 7.0
    assert "style_palette_overlap" in score.applied_rules


def test_parisian_chic_profile_resolution(provider: StyleKnowledgeProvider) -> None:
    evaluator = StyleProfileEvaluator(provider)
    profile = evaluator.resolve_profile("parisian")
    assert profile is not None
    assert profile.id == "parisian_chic"


def test_business_professional_creativity_mismatch(provider: StyleKnowledgeProvider) -> None:
    evaluator = StyleProfileEvaluator(provider)
    profile = provider.get_style_profile("business")
    assert profile is not None
    score = evaluator.evaluate(
        profile=profile,
        colors=["navy", "white"],
        categories=["blazers"],
        creativity_level=CreativityLevel.EDITORIAL,
    )
    assert "creativity_profile_mismatch" in score.applied_rules


def test_conservative_rejects_excessive_focal_points() -> None:
    resolver = CreativityLevelResolver()
    score = resolver.evaluate_behavior(
        creativity_level=CreativityLevel.CONSERVATIVE,
        statement_piece_count=3,
        has_intentional_contrast=True,
    )
    assert any("Conservative styling prefers" in warning for warning in score.warnings)


def test_bold_allows_controlled_contrast() -> None:
    resolver = CreativityLevelResolver()
    score = resolver.evaluate_behavior(
        creativity_level=CreativityLevel.BOLD,
        statement_piece_count=2,
        has_intentional_contrast=True,
    )
    assert "bold_contrast_bonus" in score.applied_rules


def test_editorial_allows_color_blocking_tolerance() -> None:
    evaluator = ColorHarmonyEvaluator()
    score, _ = evaluator.evaluate(
        ["cobalt", "camel", "orange"],
        creativity_level=CreativityLevel.EDITORIAL,
    )
    assert score.score >= 6.0


def test_default_creativity_level_when_missing() -> None:
    resolver = CreativityLevelResolver()
    assert resolver.resolve(None) == DEFAULT_CREATIVITY_LEVEL


def test_leather_and_cashmere_texture_pairing() -> None:
    evaluator = TextureMatchingEvaluator()
    score, relationship = evaluator.evaluate(
        ["leather", "cashmere"],
        creativity_level=CreativityLevel.ELEGANT,
    )
    assert relationship == "luxury contrast"
    assert score.score >= 7.0


def test_denim_and_silk_texture_pairing() -> None:
    evaluator = TextureMatchingEvaluator()
    score, relationship = evaluator.evaluate(
        ["denim", "silk"],
        creativity_level=CreativityLevel.TRENDY,
    )
    assert relationship == "elevated casual contrast"


def test_leather_and_lace_texture_pairing() -> None:
    evaluator = TextureMatchingEvaluator()
    score, relationship = evaluator.evaluate(
        ["leather", "lace"],
        creativity_level=CreativityLevel.BOLD,
    )
    assert relationship == "bold romantic contrast"


def test_unknown_texture_handling() -> None:
    evaluator = TextureMatchingEvaluator()
    score, relationship = evaluator.evaluate(
        ["unknown_material"],
        creativity_level=CreativityLevel.ELEGANT,
    )
    assert relationship is None
    assert score.missing_data


def test_one_statement_piece_balance_bonus() -> None:
    detector = StatementPieceDetector()
    adjustment, reasons, _ = detector.evaluate_balance(
        statement_pieces=["Statement coat"],
        creativity_level=CreativityLevel.ELEGANT,
        max_allowed=1,
    )
    assert adjustment > 0
    assert reasons


def test_multiple_statement_pieces_penalty() -> None:
    detector = StatementPieceDetector()
    adjustment, _, warnings = detector.evaluate_balance(
        statement_pieces=["Statement coat", "Neon bag", "Printed skirt"],
        creativity_level=CreativityLevel.ELEGANT,
        max_allowed=1,
    )
    assert adjustment < 0
    assert warnings


def test_editorial_statement_exception_bounded() -> None:
    detector = StatementPieceDetector()
    conservative_adjustment, _, _ = detector.evaluate_balance(
        statement_pieces=["Statement coat", "Neon bag", "Printed skirt"],
        creativity_level=CreativityLevel.ELEGANT,
        max_allowed=1,
    )
    editorial_adjustment, _, _ = detector.evaluate_balance(
        statement_pieces=["Statement coat", "Neon bag", "Printed skirt"],
        creativity_level=CreativityLevel.EDITORIAL,
        max_allowed=3,
    )
    assert editorial_adjustment > conservative_adjustment


def test_validator_rejects_invented_item_id() -> None:
    validator = ResponseValidator()
    allowed = frozenset({UUID("11111111-1111-4111-8111-111111111101")})
    raw = """
    {
      "assistant_message": "Try this look.",
      "recommended_item_ids": ["22222222-2222-4222-8222-222222222222"]
    }
    """
    result = validator.validate_and_repair(
        raw,
        ValidationContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            allowed_item_ids=allowed,
            allowed_outfit_ids=frozenset(),
        ),
    )
    assert result.output.recommended_item_ids == []
    assert result.repaired is True


def test_validator_injects_backend_fashion_scores(provider: StyleKnowledgeProvider) -> None:
    engine = FashionIntelligenceEngine(provider)
    wardrobe_context = _sample_wardrobe_context()
    brief = engine.build_brief(
        wardrobe_context=wardrobe_context,
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        requested_style="quiet_luxury",
    )
    validator = ResponseValidator()
    result = validator.validate_and_repair(
        '{"assistant_message": "A quiet luxury look."}',
        ValidationContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            allowed_item_ids=frozenset({item.id for item in wardrobe_context.wardrobe_items}),
            allowed_outfit_ids=frozenset(),
            backend_fashion_scores=brief.fashion_scores,
        ),
    )
    assert result.output.fashion_scores == brief.fashion_scores


def test_validator_handles_malformed_output() -> None:
    validator = ResponseValidator()
    with pytest.raises(Exception):
        validator.validate_and_repair(
            "not json",
            ValidationContext(
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                allowed_item_ids=frozenset(),
                allowed_outfit_ids=frozenset(),
            ),
        )


def test_validator_accepts_plain_text_style_answers() -> None:
    validator = ResponseValidator()
    result = validator.validate_and_repair(
        "Navy and cream keep red calm without adding another loud hue.",
        ValidationContext(
            intent=AdelleIntent.STYLE_QUESTION,
            allowed_item_ids=frozenset(),
            allowed_outfit_ids=frozenset(),
            user_message="What colors work with red?",
        ),
    )
    assert "navy" in result.output.assistant_message.lower()


def test_global_fashion_knowledge_is_indexed(tmp_path, primary_user) -> None:
    vector_store = LocalVectorStore(storage_path=tmp_path / "vectors.json")

    class _Embedder:
        def embed(self, text: str) -> tuple[float, ...]:
            return (float(len(text)), 1.0, 0.0)

    ingester = KnowledgeDocumentIngester(
        style_knowledge_provider=StyleKnowledgeProvider(),
        embedding_service=_Embedder(),
        vector_store=vector_store,
    )
    ingester.ensure_global_index()
    results = vector_store.search(
        query_embedding=(500.0, 1.0, 0.0),
        top_k=5,
        allowed_collections=frozenset({RagCollection.FASHION_GUIDES}),
        user_id=primary_user.id,
    )
    assert results
    assert any(doc.collection == RagCollection.FASHION_GUIDES for doc in results)


def test_fashion_knowledge_loader_chunks_markdown() -> None:
    loader = FashionKnowledgeLoader()
    chunks = loader.load_chunks()
    assert len(chunks) >= 24
    assert any(chunk.topic == "color_theory" for chunk in chunks)


def test_unchanged_global_knowledge_is_not_reembedded(tmp_path) -> None:
    vector_store = LocalVectorStore(storage_path=tmp_path / "vectors.json")

    class _Embedder:
        def __init__(self) -> None:
            self.calls = 0

        def embed(self, text: str) -> tuple[float, ...]:
            self.calls += 1
            return (1.0, 2.0)

    embedder = _Embedder()
    ingester = KnowledgeDocumentIngester(
        style_knowledge_provider=StyleKnowledgeProvider(),
        embedding_service=embedder,
        vector_store=vector_store,
    )
    ingester.ensure_global_index()
    first_calls = embedder.calls
    ingester.ensure_global_index()
    assert embedder.calls == first_calls


def test_engine_builds_stylist_brief(engine: FashionIntelligenceEngine) -> None:
    brief = engine.build_brief(
        wardrobe_context=_sample_wardrobe_context(),
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        requested_style="quiet_luxury",
        creativity_level=2,
    )
    assert brief.creativity_level == 2
    assert brief.style_profile_id == "quiet_luxury"
    assert brief.fashion_scores.color_harmony.score >= 0.0
    assert brief.analyzed_items
    assert brief.color_composition_mode
    assert brief.styling_category
    assert brief.fashion_scores.color_creativity is not None
    assert brief.fashion_scores.editorial_impact is not None
    assert brief.response_style


def test_surprise_me_boosts_creativity(engine: FashionIntelligenceEngine) -> None:
    brief = engine.build_brief(
        wardrobe_context=_sample_wardrobe_context(),
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_message="Surprise me with something bold for tonight.",
        creativity_level=2,
    )
    assert brief.creativity_level >= 4
    assert "surprise_me" in brief.creative_request_signals
    assert brief.styling_category in {"Bold", "Editorial", "Avant-Garde"}


def test_japanese_request_sets_japanese_harmony_mode(engine: FashionIntelligenceEngine) -> None:
    brief = engine.build_brief(
        wardrobe_context=_sample_wardrobe_context(),
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_message="I want Japanese-inspired color combinations.",
        creativity_level=2,
    )
    assert brief.color_composition_mode == "japanese_harmony"
    assert "japanese_color_request" in brief.creative_request_signals


def test_editorial_request_sets_high_creativity(engine: FashionIntelligenceEngine) -> None:
    brief = engine.build_brief(
        wardrobe_context=_sample_wardrobe_context(),
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_message="Give me a Vogue style editorial outfit.",
        creativity_level=2,
    )
    assert brief.creativity_level == 5
    assert brief.color_composition_mode == "editorial_color_blocking"
    assert brief.fashion_scores.editorial_impact is not None
    assert brief.fashion_scores.editorial_impact.score >= 5.0


def test_japanese_color_evaluator_detects_kasane() -> None:
    from app.ai.intelligence.japanese_color import JapaneseColorEvaluator

    evaluator = JapaneseColorEvaluator()
    score, relationship = evaluator.evaluate(["navy", "ivory"], season="summer")
    assert "kasane_layered_color_bonus" in score.applied_rules or "ma_negative_space_bonus" in score.applied_rules
    assert relationship in {"kasane_no_irome", "shibui", "ma", "seasonal_harmony"}


def test_color_creativity_score_for_editorial_mode() -> None:
    from app.ai.intelligence.editorial_scoring import EditorialScoringEvaluator
    from app.ai.intelligence.schemas import ColorCompositionMode, CreativityLevel

    evaluator = EditorialScoringEvaluator()
    score = evaluator.evaluate_color_creativity(
        creativity_level=CreativityLevel.EDITORIAL,
        color_mode=ColorCompositionMode.EDITORIAL_COLOR_BLOCKING,
        color_harmony_score=8.0,
        has_intentional_contrast=True,
        statement_piece_count=1,
    )
    assert score.score >= 7.0
    assert "color_mode:editorial_color_blocking" in score.applied_rules


def test_avant_garde_requires_editorial_creativity() -> None:
    from app.ai.intelligence.editorial_scoring import EditorialScoringEvaluator
    from app.ai.intelligence.schemas import ColorCompositionMode, CreativityLevel

    evaluator = EditorialScoringEvaluator()
    score = evaluator.evaluate_color_creativity(
        creativity_level=CreativityLevel.ELEGANT,
        color_mode=ColorCompositionMode.AVANT_GARDE,
        color_harmony_score=7.0,
        has_intentional_contrast=True,
        statement_piece_count=1,
    )
    assert "avant_garde_guardrail" in score.applied_rules


def _sample_wardrobe_context() -> WardrobeContext:
    item = WardrobeItemContext(
        id=UUID("11111111-1111-4111-8111-111111111101"),
        name="Camel blazer",
        category="blazers",
        color="camel",
        season="autumn",
        occasion="work",
        brand="Test",
        is_favorite=True,
        tags=["tailored"],
    )
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(requested_style="quiet_luxury"),
        wardrobe_summary=WardrobeSummary(total_items=1),
        wardrobe_items=[item],
    )
