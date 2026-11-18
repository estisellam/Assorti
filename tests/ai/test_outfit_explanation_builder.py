"""Tests for structured outfit explanation building."""

from uuid import uuid4

from app.ai.fashion_intelligence.evaluators._utils import build_result
from app.ai.fashion_intelligence.explanation_builder import OutfitExplanationBuilder
from app.ai.fashion_intelligence.schemas import DimensionScores, FashionEvaluationReport
from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.recommendation.engine import OutfitCandidate


def _candidate(score: float, index: int = 0) -> OutfitCandidate:
    return OutfitCandidate(
        item_ids=(uuid4(), uuid4()),
        score=score,
        rationale_tags=(f"candidate-{index}",),
    )


def _brief(index: int, *, items: list[dict[str, str]] | None = None) -> OutfitCandidateBrief:
    return OutfitCandidateBrief(
        candidate_index=index,
        item_ids=[uuid4(), uuid4()],
        engine_score=0.8,
        items=items
        or [
            {"name": "Navy Blazer", "category": "outerwear", "color": "navy", "style": "classic"},
            {"name": "Cream Trousers", "category": "pants", "color": "cream", "style": "classic"},
            {"name": "Brown Loafers", "category": "shoes", "color": "brown", "style": "classic"},
        ],
    )


def _winner_report(index: int = 0) -> FashionEvaluationReport:
    return FashionEvaluationReport(
        candidate_index=index,
        item_ids=[uuid4(), uuid4(), uuid4()],
        engine_score=0.82,
        dimension_scores=DimensionScores(
            color_harmony=8.5,
            style=8.0,
            texture=7.2,
            composition=7.8,
            occasion=8.4,
        ),
        overall_score=8.2,
        module_results=[
            build_result(
                module_id="color_theory",
                name="Color Theory",
                score=8.5,
                confidence=0.9,
                principles=["Neutral palette"],
                explanation="The palette follows neutral color harmony.",
            ),
            build_result(
                module_id="style_theory",
                name="Style Theory",
                score=8.0,
                confidence=0.85,
                principles=["Quiet Luxury"],
                explanation="Style direction aligns with quiet luxury.",
            ),
            build_result(
                module_id="occasion",
                name="Occasion",
                score=8.4,
                confidence=0.88,
                principles=["Smart casual dress code"],
                explanation="The combination meets smart casual requirements.",
            ),
            build_result(
                module_id="proportion",
                name="Proportion",
                score=7.8,
                confidence=0.8,
                principles=["Structured layering"],
                explanation="Outerwear refines silhouette proportion.",
            ),
            build_result(
                module_id="texture",
                name="Texture",
                score=7.2,
                confidence=0.75,
                principles=["Mixed texture contrast"],
                explanation="Fabric textures add subtle contrast.",
            ),
        ],
        applied_principles=[
            AppliedFashionPrinciple(module_id="color_theory", principle="Neutral palette"),
            AppliedFashionPrinciple(module_id="style_theory", principle="Quiet Luxury"),
            AppliedFashionPrinciple(module_id="occasion", principle="Smart casual dress code"),
        ],
        weight_profile="quiet_luxury",
    )


def _loser_report(index: int = 1) -> FashionEvaluationReport:
    return FashionEvaluationReport(
        candidate_index=index,
        item_ids=[uuid4(), uuid4()],
        engine_score=0.76,
        dimension_scores=DimensionScores(
            color_harmony=6.8,
            style=7.0,
            texture=7.0,
            composition=7.0,
            occasion=7.1,
            season=7.0,
            versatility=7.0,
            balance=7.0,
            personalization=7.0,
        ),
        overall_score=7.0,
        module_results=[],
        applied_principles=[],
    )


class TestOutfitExplanationBuilder:
    """Structured explanations are derived from evaluator outputs only."""

    def test_builds_grounded_explanation_from_evaluation_report(self) -> None:
        builder = OutfitExplanationBuilder()
        candidates = [_candidate(0.82, 0), _candidate(0.76, 1)]
        briefs = [_brief(0), _brief(1, items=[{"name": "Red Dress", "category": "dress"}])]
        reports = [_winner_report(0), _loser_report(1)]
        selected_items = [
            {"id": str(uuid4()), "name": "Navy Blazer", "category": "outerwear", "color": "navy"},
            {"id": str(uuid4()), "name": "Cream Trousers", "category": "pants", "color": "cream"},
            {"id": str(uuid4()), "name": "Brown Loafers", "category": "shoes", "color": "brown"},
        ]

        explanation = builder.build(
            selected_index=0,
            candidates=candidates,
            briefs=briefs,
            evaluation_reports=reports,
            selected_items=selected_items,
            style_profile_name="Quiet Luxury",
            color_relationship="neutral palette",
        )

        assert explanation is not None
        assert len(explanation.selected_garments) == 3
        assert explanation.selected_garments[0].item_name == "Navy Blazer"
        assert "Neutral palette" in explanation.applied_fashion_principles
        assert explanation.style_profile_name == "Quiet Luxury"
        assert explanation.color_harmony_notes
        assert explanation.style_notes
        assert explanation.occasion_notes
        assert explanation.narrative_seeds
        assert all(seed.endswith(".") for seed in explanation.narrative_seeds)

    def test_narrative_seeds_reference_selected_garments_only(self) -> None:
        builder = OutfitExplanationBuilder()
        explanation = builder.build(
            selected_index=0,
            candidates=[_candidate(0.82, 0)],
            briefs=[_brief(0)],
            evaluation_reports=[_winner_report(0)],
            selected_items=[
                {"id": str(uuid4()), "name": "Brown Loafers", "category": "shoes", "color": "brown"},
            ],
            color_relationship="neutral palette",
        )

        assert explanation is not None
        joined = " ".join(explanation.narrative_seeds).lower()
        assert "loafers" in joined or "brown" in joined
        assert "red dress" not in joined

    def test_includes_rejected_alternatives(self) -> None:
        builder = OutfitExplanationBuilder()
        explanation = builder.build(
            selected_index=0,
            candidates=[_candidate(0.82, 0), _candidate(0.76, 1)],
            briefs=[_brief(0), _brief(1, items=[{"name": "Red Dress", "category": "dress"}])],
            evaluation_reports=[_winner_report(0), _loser_report(1)],
            selected_items=[
                {"id": str(uuid4()), "name": "Navy Blazer", "category": "outerwear"},
            ],
        )

        assert explanation is not None
        assert explanation.rejected_alternatives
        assert explanation.rejected_alternatives[0].candidate_index == 1
        assert "color harmony" in explanation.rejected_alternatives[0].reason.lower()

    def test_returns_none_without_evaluation_reports(self) -> None:
        builder = OutfitExplanationBuilder()
        explanation = builder.build(
            selected_index=0,
            candidates=[_candidate(0.82, 0)],
            briefs=[_brief(0)],
            evaluation_reports=[],
            selected_items=[{"id": str(uuid4()), "name": "Navy Blazer", "category": "outerwear"}],
        )
        assert explanation is None

    def test_records_low_dimension_compromises(self) -> None:
        builder = OutfitExplanationBuilder()
        report = _winner_report(0)
        report = report.model_copy(
            update={
                "dimension_scores": report.dimension_scores.model_copy(update={"texture": 5.5}),
            }
        )
        explanation = builder.build(
            selected_index=0,
            candidates=[_candidate(0.82, 0)],
            briefs=[_brief(0)],
            evaluation_reports=[report],
            selected_items=[{"id": str(uuid4()), "name": "Navy Blazer", "category": "outerwear"}],
        )

        assert explanation is not None
        assert any("texture" in compromise.lower() for compromise in explanation.compromises)

    def test_builds_decision_trace_and_preference_notes(self) -> None:
        builder = OutfitExplanationBuilder()
        from app.ai.fashion_intelligence.evaluators._utils import build_result

        report = _winner_report(0)
        report.module_results.append(
            build_result(
                module_id="user_preference",
                name="User Preference",
                score=8.1,
                confidence=0.88,
                principles=["Favorite color: cream"],
                explanation=(
                    "This outfit ranked higher because neutral palettes match your "
                    "consistently preferred cream combinations (confidence 88%)."
                ),
            )
        )
        explanation = builder.build(
            selected_index=0,
            candidates=[_candidate(0.82, 0), _candidate(0.76, 1)],
            briefs=[_brief(0), _brief(1)],
            evaluation_reports=[report, _loser_report(1)],
            selected_items=[
                {"id": str(uuid4()), "name": "Cream Trousers", "category": "pants", "color": "cream"},
            ],
        )

        assert explanation is not None
        assert explanation.preference_notes
        assert explanation.decision_trace is not None
        assert explanation.decision_trace.candidates_evaluated == 2
        assert explanation.decision_trace.winning_quality_score is not None
        assert "user_preference" in explanation.decision_trace.knowledge_modules_used

        builder = OutfitExplanationBuilder()
        report = _winner_report(0)
        report.module_results[2] = build_result(
            module_id="occasion",
            name="Occasion",
            score=9.0,
            confidence=0.9,
            principles=["Formal dress code"],
            explanation="The look meets formal occasion requirements.",
        )
        explanation = builder.build(
            selected_index=0,
            candidates=[_candidate(0.82, 0)],
            briefs=[_brief(0)],
            evaluation_reports=[report],
            selected_items=[
                {"id": str(uuid4()), "name": "Brown Loafers", "category": "shoes"},
            ],
        )

        assert explanation is not None
        assert any("formality" in seed.lower() for seed in explanation.narrative_seeds)
