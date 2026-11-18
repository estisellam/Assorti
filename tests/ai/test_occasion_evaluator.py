"""Tests for calendar-aware occasion evaluation."""

from uuid import uuid4

from app.ai.fashion_intelligence.evaluators.occasion import OccasionEvaluator
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief


def test_occasion_evaluator_prioritizes_calendar_sport_over_formal_pieces() -> None:
    evaluator = OccasionEvaluator()
    athletic_candidate = OutfitCandidateBrief(
        candidate_index=0,
        item_ids=[uuid4(), uuid4()],
        engine_score=0.7,
        items=[
            {"category": "Sneakers", "color": "white", "style": "sporty"},
            {"category": "Leggings", "color": "black", "style": "athletic"},
        ],
    )
    formal_candidate = OutfitCandidateBrief(
        candidate_index=1,
        item_ids=[uuid4(), uuid4()],
        engine_score=0.7,
        items=[
            {"category": "Blazer", "color": "navy", "style": "classic"},
            {"category": "Dress shirt", "color": "white", "style": "business"},
        ],
    )
    context = CandidateEvaluationContext(
        occasion="casual",
        calendar_occasion="Gym workout",
        styling_target_date=__import__("datetime").date(2026, 8, 31),
        scheduled_events_prompt="Scheduled Events for Monday, Aug 31 2026:\n- Gym workout (Occasion Type: Sport, Time: 7:00 AM)",
    )
    athletic_result = evaluator.evaluate(athletic_candidate, context)
    formal_result = evaluator.evaluate(formal_candidate, context)
    assert athletic_result.score > formal_result.score
    assert "Calendar Sport occasion" in athletic_result.applied_principles[0].principle or any(
        "Sport" in principle.principle for principle in athletic_result.applied_principles
    )
