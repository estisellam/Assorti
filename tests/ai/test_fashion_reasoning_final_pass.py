"""Adele's behind-the-scenes final pick among the top engine candidates."""

from types import SimpleNamespace
from uuid import uuid4

from app.ai.fashion_reasoning.schemas import (
    FashionReasoningRequest,
    FashionReasoningResult,
    OutfitCandidateBrief,
)
from app.ai.services.adelle_service import AdelleService, AdelleServiceConfig


def _candidates(count):
    return [SimpleNamespace(score=1.0 - 0.1 * index, item_ids=(uuid4(),)) for index in range(count)]


def _request(candidates):
    return FashionReasoningRequest(
        user_message="dinner",
        candidates=[
            OutfitCandidateBrief(candidate_index=index, item_ids=list(c.item_ids), engine_score=c.score)
            for index, c in enumerate(candidates)
        ],
    )


def _service(agent, *, enabled=True, top_k=3, request=None):
    return SimpleNamespace(
        _fashion_reasoning_agent=agent,
        _config=AdelleServiceConfig(
            temperature=0.2,
            max_conversation_messages=10,
            model_name="m",
            fashion_reasoning_llm_final_pass=enabled,
            fashion_reasoning_top_k=top_k,
        ),
        _build_reasoning_request=lambda **_: request,
    )


def _agent(pick, *, fail=False):
    def select(subset, knowledge):
        if fail:
            raise RuntimeError("model down")
        chosen = subset.candidates[pick]
        return FashionReasoningResult(
            winning_item_ids=tuple(chosen.item_ids),
            confidence=0.8,
            short_explanation="Warm tones carry the look.",
            selected_candidate_index=pick,
        )

    return SimpleNamespace(
        _llm_gateway=object(),
        _build_knowledge=lambda subset: None,
        _select_with_llm=select,
    )


def _run(service, candidates, monkeypatch, exclusive=True):
    monkeypatch.setattr(
        "app.ai.recommendation.outfit_validator.select_first_exclusive_valid_candidate",
        lambda items, items_by_id: items[0] if exclusive else None,
    )
    return AdelleService._llm_final_pass(
        service,
        user_message="dinner", occasion=None, season=None, style=None,
        stylist_brief=None, briefs=[], evaluation_reports=[],
        wardrobe_context=None, candidates=candidates, user_constraints=None,
        deterministic_index=0, items_by_id={},
    )


def test_model_pick_overrides_the_deterministic_winner(monkeypatch):
    candidates = _candidates(5)
    service = _service(_agent(pick=1), request=_request(candidates))
    index, result = _run(service, candidates, monkeypatch)
    assert index == 1
    assert result.selected_candidate_index == 1
    assert result.winning_item_ids == tuple(candidates[1].item_ids)


def test_pick_is_limited_to_the_top_candidates(monkeypatch):
    candidates = _candidates(8)
    service = _service(_agent(pick=2), top_k=3, request=_request(candidates))
    index, _ = _run(service, candidates, monkeypatch)
    assert index in {0, 1, 2}


def test_model_failure_keeps_the_deterministic_winner(monkeypatch):
    candidates = _candidates(4)
    service = _service(_agent(pick=1, fail=True), request=_request(candidates))
    assert _run(service, candidates, monkeypatch) is None


def test_invalid_pick_is_rejected(monkeypatch):
    candidates = _candidates(4)
    service = _service(_agent(pick=1), request=_request(candidates))
    assert _run(service, candidates, monkeypatch, exclusive=False) is None


def test_disabled_flag_or_no_model_skips_the_pass(monkeypatch):
    candidates = _candidates(4)
    request = _request(candidates)
    assert _run(_service(_agent(1), enabled=False, request=request), candidates, monkeypatch) is None
    no_model = SimpleNamespace(_llm_gateway=None)
    assert _run(_service(no_model, request=request), candidates, monkeypatch) is None
    assert _run(_service(None, request=request), candidates, monkeypatch) is None
