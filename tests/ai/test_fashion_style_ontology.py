"""Tests for style archetype ontology and trend intelligence."""

from __future__ import annotations

from uuid import uuid4
from unittest.mock import patch

from app.ai.fashion_intelligence.evaluators.style_theory import StyleTheoryEvaluator
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_knowledge.retriever import FashionKnowledgeRetriever
from app.ai.fashion_knowledge.schemas import KnowledgeEvaluationContext
from app.ai.fashion_knowledge.style_ontology import (
    evaluate_archetype_alignment,
    get_style_archetype,
    get_style_ontology_registry,
)
from app.ai.fashion_knowledge.trend_service import TrendRetrievalService
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.persona.system import ADELE_SYSTEM_PERSONA, STYLE_ARCHETYPE_GROUNDING


class TestStyleArchetypeOntology:
    def test_resolves_classic_aliases(self) -> None:
        archetype = get_style_archetype("timeless")
        assert archetype is not None
        assert archetype.id == "classic_timeless"

    def test_lists_five_core_archetypes(self) -> None:
        archetypes = get_style_ontology_registry().list_archetypes()
        archetype_ids = {entry.id for entry in archetypes}
        assert archetype_ids == {
            "classic_timeless",
            "bold_avant_garde",
            "minimalist",
            "casual_chic",
            "romantic",
        }

    def test_evaluate_alignment_cites_architectural_rules(self) -> None:
        result = evaluate_archetype_alignment(
            style="classic",
            colors=("navy", "cream"),
            categories=("blazer", "trousers"),
            materials=("wool", "cotton"),
            occasion="work",
        )
        assert result is not None
        assert "Neutral palette balance" in result.applied_rules
        assert any(
            rule in result.applied_rules
            for rule in ("Structured layering", "Rule of thirds silhouette")
        )


class TestTrendRetrievalService:
    def test_timeout_during_live_fetch_uses_fallback(self) -> None:
        service = TrendRetrievalService()
        with patch.object(service, "_fetch_live_reports", side_effect=TimeoutError()):
            reports = service.get_current_trends()
        assert reports
        assert reports[0].season

    def test_summarize_for_prompt_includes_tags(self) -> None:
        service = TrendRetrievalService()
        with patch.object(service, "_fetch_live_reports", return_value=[]):
            reports = service.get_current_trends()
        summary = service.summarize_for_prompt(reports)
        assert "Colors:" in summary
        assert "Silhouettes:" in summary
        assert reports[0].mood in summary


class TestGroundedStyleTheory:
    def test_evaluator_cites_architectural_rules_for_classic(self) -> None:
        evaluator = StyleTheoryEvaluator()
        candidate = OutfitCandidateBrief(
            candidate_index=0,
            item_ids=[uuid4()],
            engine_score=0.8,
            items=[
                {
                    "name": "Navy Blazer",
                    "category": "Blazers",
                    "color": "navy",
                    "material": "wool",
                    "style": "classic",
                },
                {
                    "name": "Camel Trousers",
                    "category": "Trousers",
                    "color": "camel",
                    "material": "wool",
                    "style": "classic",
                },
            ],
        )
        result = evaluator.evaluate(
            candidate,
            CandidateEvaluationContext(style="classic", occasion="work"),
        )
        cited = [entry.principle for entry in result.applied_principles]
        blob = " ".join(cited) + " " + result.explanation
        assert "Neutral palette balance" in blob or "neutral" in blob.lower()
        assert "Style purity" not in blob

    def test_retriever_attaches_archetype_and_trends(self) -> None:
        retriever = FashionKnowledgeRetriever()
        with patch(
            "app.ai.fashion_knowledge.retriever.get_trend_retrieval_service"
        ) as mock_trend_service:
            service = TrendRetrievalService()
            service._ensure_config()
            mock_trend_service.return_value = service
            with patch.object(service, "_fetch_live_reports", return_value=[]):
                bundle = retriever.retrieve(
                    KnowledgeEvaluationContext(
                        user_message="Classic office look",
                        occasion="work",
                        season="autumn",
                        style="classic",
                    )
                )
        assert bundle.style_archetype is not None
        assert bundle.style_archetype.id == "classic_timeless"
        assert bundle.trend_reports
        assert any(
            principle.module_id in {"style_archetype", "trend_intelligence"}
            for principle in bundle.principles
        )


class TestPersonaGrounding:
    def test_system_persona_includes_archetype_grounding(self) -> None:
        assert STYLE_ARCHETYPE_GROUNDING in ADELE_SYSTEM_PERSONA
        assert "Neutral palette balance" in ADELE_SYSTEM_PERSONA
