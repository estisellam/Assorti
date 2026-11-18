"""Tests for Adèle fashion reasoning agent."""

import json
from unittest.mock import Mock
from uuid import UUID

from app.ai.fashion_intelligence.engine import OutfitFashionIntelligenceEngine
from app.ai.fashion_knowledge.registry import FashionKnowledgeRegistry
from app.ai.fashion_reasoning.agent import AdeleFashionReasoningAgent
from app.ai.fashion_reasoning.schemas import FashionReasoningRequest, OutfitCandidateBrief
from app.ai.gateway.base import LLMGateway


def _candidate(index: int, score: float, suffix: str) -> OutfitCandidateBrief:
    base = index + 1
    top_id = UUID(f"aaaaaaa{base}-aaaa-4aaa-8aaa-aaaaaaaaaa01")
    bottom_id = UUID(f"aaaaaaa{base}-aaaa-4aaa-8aaa-aaaaaaaaaa02")
    shoe_id = UUID(f"aaaaaaa{base}-aaaa-4aaa-8aaa-aaaaaaaaaa03")
    return OutfitCandidateBrief(
        candidate_index=index,
        item_ids=[top_id, bottom_id, shoe_id],
        engine_score=score,
        items=[
            {
                "id": str(top_id),
                "name": f"Top {suffix}",
                "category": "Top",
                "color": "navy",
                "material": "silk",
                "style": "quiet luxury",
            },
            {
                "id": str(bottom_id),
                "name": f"Trousers {suffix}",
                "category": "Trousers",
                "color": "cream",
                "material": "wool",
                "style": "quiet luxury",
            },
            {
                "id": str(shoe_id),
                "name": f"Loafers {suffix}",
                "category": "Loafers",
                "color": "brown",
                "material": "leather",
                "style": "quiet luxury",
            },
        ],
        rationale_tags=["classic_combination"],
    )


class TestAdeleFashionReasoningAgent:
    """Candidate evaluation and winner selection."""

    def test_single_candidate_skips_llm(self) -> None:
        agent = AdeleFashionReasoningAgent(llm_gateway=None)
        candidate = _candidate(0, 0.82, "A")
        result = agent.select_best(
            FashionReasoningRequest(
                user_message="Build me a work look",
                occasion="work",
                style="quiet_luxury",
                candidates=[candidate],
            )
        )
        assert result.winning_item_ids == tuple(candidate.item_ids)
        assert result.confidence >= 0.6

    def test_fallback_selects_highest_engine_score(self) -> None:
        agent = AdeleFashionReasoningAgent(
            llm_gateway=None,
            knowledge_registry=FashionKnowledgeRegistry(),
        )
        low = _candidate(0, 0.55, "A")
        high = _candidate(1, 0.91, "B")
        result = agent.select_best(
            FashionReasoningRequest(
                user_message="Old money dinner outfit",
                occasion="dinner",
                style="old_money",
                candidates=[low, high],
            )
        )
        assert result.selected_candidate_index == 1
        assert result.winning_item_ids == tuple(high.item_ids)
        assert result.applied_principles

    def test_fallback_prefers_intelligence_report_when_available(self) -> None:
        intelligence = OutfitFashionIntelligenceEngine()
        context = intelligence.build_context(
            user_message="Work outfit",
            occasion="work",
            season="autumn",
            style="quiet_luxury",
            creativity_level=3,
        )
        low = _candidate(0, 0.91, "A")
        high = _candidate(1, 0.55, "B")
        reports = intelligence.evaluate_candidates(candidates=[low, high], context=context)
        agent = AdeleFashionReasoningAgent(llm_gateway=None)
        result = agent.select_best(
            FashionReasoningRequest(
                user_message="Work outfit",
                occasion="work",
                style="quiet_luxury",
                candidates=[low, high],
                evaluation_reports=reports,
            )
        )
        assert result.intelligence_overall_score is not None
        assert result.winning_item_ids
        assert "fashion intelligence" not in result.short_explanation.lower()
        assert "/10" not in result.short_explanation

    def test_fallback_explanation_is_user_facing(self) -> None:
        agent = AdeleFashionReasoningAgent(llm_gateway=None)
        low = _candidate(0, 0.55, "A")
        high = _candidate(1, 0.91, "B")
        result = agent.select_best(
            FashionReasoningRequest(
                user_message="Office outfit",
                occasion="office",
                style="classic",
                candidates=[low, high],
            )
        )
        lowered = result.short_explanation.lower()
        assert "score" not in lowered
        assert "penalty" not in lowered
        assert "candidate" not in lowered

    def test_llm_reasoning_selects_requested_candidate(self) -> None:
        gateway = Mock(spec=LLMGateway)
        gateway.complete.return_value = json.dumps(
            {
                "selected_candidate_index": 1,
                "confidence": 0.88,
                "applied_principles": [
                    "Analogous color palette",
                    "Quiet luxury",
                    "Balanced silhouette",
                ],
                "rejected_candidate_indexes": [0],
                "short_explanation": "The cream and navy pairing feels refined and office-ready.",
            }
        )
        agent = AdeleFashionReasoningAgent(
            llm_gateway=gateway,
            knowledge_registry=FashionKnowledgeRegistry(),
        )
        result = agent.select_best(
            FashionReasoningRequest(
                user_message="Work outfit please",
                occasion="work",
                style="quiet_luxury",
                candidates=[_candidate(0, 0.7, "A"), _candidate(1, 0.68, "B")],
            )
        )
        assert result.selected_candidate_index == 1
        assert result.confidence == 0.88
        assert any("Quiet luxury" in principle.principle for principle in result.applied_principles)
        assert "refined" in result.short_explanation
