"""FashionReasoningProvider, planner, and constraint validator."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from app.ai.providers.exceptions import ProviderTimeoutError, ProviderUnavailableError
from app.ai.providers.fashion import (
    FashionCandidateItem,
    FashionHardConstraints,
    FashionPlan,
    FashionPlanRequest,
)
from app.ai.providers.fashion_deterministic import DeterministicFashionProvider
from app.ai.providers.fashion_remote import RemoteFashionProvider
from app.ai.providers.personal_brain import personal_context_from_profile
from app.ai.preference_learning.schemas import PreferenceSignal, UserPreferenceProfile
from app.ai.recommendation.constraint_validator import validate_fashion_selection
from app.ai.recommendation.candidate_retrieval import pool_from_outfits
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.outfit_planner import OutfitPlanner
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.styling.styling_context import StylingContext


def _id(n: int) -> UUID:
    return UUID(f"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa{n:02d}")


def _item(
    item_id: UUID,
    *,
    category: str,
    name: str,
    color: str = "black",
    heel: str | None = None,
) -> WardrobeItemContext:
    meta = GarmentFashionMetadata(
        engine_bucket="shoe" if category.lower() in {"shoes", "shoe"} else category.lower(),
        primary_color=color,
        heel_category=heel,
        shoe_type="heel" if heel == "stiletto" else None,
    )
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=color,
        fashion_metadata=meta,
    )


TOP = _id(1)
BOTTOM = _id(2)
SHOE_FLAT = _id(3)
SHOE_HEEL = _id(4)
DRESS = _id(5)
SKIRT = _id(6)


def _wardrobe() -> dict[UUID, WardrobeItemContext]:
    return {
        TOP: _item(TOP, category="Top", name="Silk blouse", color="navy"),
        BOTTOM: _item(BOTTOM, category="Trousers", name="Cream trousers", color="cream"),
        SKIRT: _item(SKIRT, category="Skirt", name="Black skirt", color="black"),
        SHOE_FLAT: _item(SHOE_FLAT, category="Shoes", name="Leather loafers", color="brown", heel="flat"),
        SHOE_HEEL: _item(SHOE_HEEL, category="Shoes", name="Zebra stilettos", color="black", heel="stiletto"),
        DRESS: _item(DRESS, category="Dress", name="Slip dress", color="black"),
    }


def _pool(outfits: list[tuple[UUID, ...]]):
    items = _wardrobe()
    candidates = [
        OutfitCandidate(item_ids=ids, score=0.8, rationale_tags=("classic",))
        for ids in outfits
    ]
    return pool_from_outfits(candidates, items), items


class _FixedProvider:
    name = "fixed"

    def __init__(self, ids: list[UUID] | Exception) -> None:
        self._ids = ids

    def compose(self, request: FashionPlanRequest) -> FashionPlan:
        if isinstance(self._ids, Exception):
            raise self._ids
        return FashionPlan(
            selected_item_ids=list(self._ids),
            reasoning_tags=["color_harmony"],
            style_direction="elegant_effortless",
            explanation="Balanced navy and cream.",
            confidence=0.84,
            provider="fixed",
            model="mock",
        )


def test_valid_structured_outfit() -> None:
    pool, _ = _pool([(TOP, BOTTOM, SHOE_FLAT)])
    planner = OutfitPlanner(_FixedProvider([TOP, BOTTOM, SHOE_FLAT]))
    result = planner.plan(
        pool=pool,
        request=FashionPlanRequest(hard_constraints=FashionHardConstraints()),
    )
    assert result.candidate is not None
    assert result.candidate.item_ids == (TOP, BOTTOM, SHOE_FLAT)
    assert result.plan.reasoning_tags == ["color_harmony"]
    assert not result.used_fallback


def test_invented_id_rejected_then_fallback() -> None:
    pool, _ = _pool([(TOP, BOTTOM, SHOE_FLAT)])
    fake = uuid4()
    planner = OutfitPlanner(
        _FixedProvider([TOP, BOTTOM, fake]),
        fallback_provider=DeterministicFashionProvider(),
        max_retries=0,
    )
    result = planner.plan(pool=pool, request=FashionPlanRequest())
    assert result.used_fallback
    assert result.candidate is not None
    assert fake not in result.candidate.item_ids


def test_id_outside_candidate_set() -> None:
    pool, items = _pool([(TOP, BOTTOM, SHOE_FLAT)])
    validation = validate_fashion_selection(
        [TOP, BOTTOM, SHOE_HEEL],
        items_by_id=items,
        allowed_ids=pool.allowed_ids,
        constraints=FashionHardConstraints(),
    )
    assert not validation.ok
    assert "id_outside_candidates" in validation.reasons


def test_missing_must_include() -> None:
    pool, items = _pool([(TOP, BOTTOM, SHOE_FLAT)])
    validation = validate_fashion_selection(
        [TOP, BOTTOM, SHOE_FLAT],
        items_by_id=items,
        allowed_ids=pool.allowed_ids,
        constraints=FashionHardConstraints(must_include_item_ids=[SKIRT]),
    )
    assert "missing_must_include" in validation.reasons


def test_no_heels_violation() -> None:
    items = _wardrobe()
    validation = validate_fashion_selection(
        [TOP, BOTTOM, SHOE_HEEL],
        items_by_id=items,
        allowed_ids=set(items),
        constraints=FashionHardConstraints(no_heels=True),
    )
    assert "no_heels_violation" in validation.reasons


def test_duplicate_ids() -> None:
    items = _wardrobe()
    validation = validate_fashion_selection(
        [TOP, TOP, BOTTOM],
        items_by_id=items,
        allowed_ids=set(items),
        constraints=FashionHardConstraints(),
    )
    assert "duplicate_ids" in validation.reasons


def test_invalid_footwear_structure() -> None:
    items = _wardrobe()
    validation = validate_fashion_selection(
        [TOP, SHOE_FLAT],
        items_by_id=items,
        allowed_ids=set(items),
        constraints=FashionHardConstraints(),
    )
    assert "missing_core_garments" in validation.reasons


def test_malformed_provider_falls_back() -> None:
    class Bad:
        name = "bad"

        def compose(self, request: FashionPlanRequest) -> FashionPlan:
            raise ValueError("not json")

    pool, _ = _pool([(TOP, BOTTOM, SHOE_FLAT)])
    planner = OutfitPlanner(Bad(), fallback_provider=DeterministicFashionProvider())
    result = planner.plan(pool=pool, request=FashionPlanRequest())
    assert result.used_fallback
    assert result.candidate is not None


def test_timeout_falls_back() -> None:
    class CountingTimeout:
        name = "counting-timeout"
        calls = 0

        def compose(self, request: FashionPlanRequest) -> FashionPlan:
            self.calls += 1
            raise ProviderTimeoutError("ollama-fashion")

    pool, _ = _pool([(TOP, BOTTOM, SHOE_FLAT)])
    provider = CountingTimeout()
    planner = OutfitPlanner(
        provider,
        fallback_provider=DeterministicFashionProvider(),
    )
    result = planner.plan(pool=pool, request=FashionPlanRequest())
    assert result.used_fallback
    assert result.candidate is not None
    assert provider.calls == 1


def test_unavailable_falls_back() -> None:
    pool, _ = _pool([(TOP, BOTTOM, SHOE_FLAT)])
    planner = OutfitPlanner(
        _FixedProvider(ProviderUnavailableError("ollama-fashion")),
        fallback_provider=DeterministicFashionProvider(),
    )
    result = planner.plan(pool=pool, request=FashionPlanRequest())
    assert result.used_fallback


def test_retry_limit_then_fallback() -> None:
    pool, _ = _pool([(TOP, BOTTOM, SHOE_FLAT)])
    planner = OutfitPlanner(
        _FixedProvider([uuid4()]),
        fallback_provider=DeterministicFashionProvider(),
        max_retries=1,
    )
    result = planner.plan(pool=pool, request=FashionPlanRequest())
    assert result.used_fallback


def test_change_shoes_locks_other_items() -> None:
    pool, items = _pool([(TOP, BOTTOM, SHOE_FLAT), (TOP, BOTTOM, SHOE_HEEL)])
    validation = validate_fashion_selection(
        [TOP, SKIRT, SHOE_FLAT],
        items_by_id=items,
        allowed_ids=set(items),
        constraints=FashionHardConstraints(locked_item_ids=[TOP, BOTTOM]),
    )
    assert "missing_locked_item" in validation.reasons


def test_keep_skirt_requires_locked_id() -> None:
    items = _wardrobe()
    validation = validate_fashion_selection(
        [TOP, BOTTOM, SHOE_FLAT],
        items_by_id=items,
        allowed_ids=set(items),
        constraints=FashionHardConstraints(locked_item_ids=[SKIRT]),
    )
    assert "missing_locked_item" in validation.reasons


def test_another_option_rejects_signature() -> None:
    items = _wardrobe()
    look = [TOP, BOTTOM, SHOE_FLAT]
    validation = validate_fashion_selection(
        look,
        items_by_id=items,
        allowed_ids=set(items),
        constraints=FashionHardConstraints(rejected_signatures=[look]),
    )
    assert "rejected_signature" in validation.reasons


def test_personal_preferences_do_not_include_email() -> None:
    profile = UserPreferenceProfile(
        favorite_colors=[PreferenceSignal(value="navy", confidence=0.8)],
        disliked_colors=[PreferenceSignal(value="orange", confidence=0.6)],
    )
    ctx = personal_context_from_profile(profile)
    dumped = ctx.model_dump()
    assert "navy" in ctx.preferred_colors
    assert "email" not in dumped
    assert "name" not in dumped


def test_hard_constraints_remain_on_styling_context() -> None:
    styling = StylingContext(no_heels=True, must_include_item_ids=[TOP])
    summary = styling.hard_constraint_summary()
    assert summary["no_heels"] is True
    assert str(TOP) in summary["must_include_item_ids"]


def test_ollama_fashion_drops_invented_ids() -> None:
    import json
    from app.ai.providers.fashion_ollama import OllamaFashionProvider

    fake_id = uuid4()

    class _Gateway:
        def complete(self, request):  # noqa: ANN001
            return json.dumps(
                {
                    "selected_item_ids": [str(TOP), str(BOTTOM), str(SHOE_FLAT), str(fake_id)],
                    "reasoning_tags": ["harmony"],
                    "style_direction": "casual",
                    "explanation": "ok",
                    "confidence": 0.7,
                }
            )

    provider = OllamaFashionProvider(_Gateway(), model="llama3.2")
    request = FashionPlanRequest(
        candidate_items=[
            FashionCandidateItem(id=TOP, engine_bucket="top"),
            FashionCandidateItem(id=BOTTOM, engine_bucket="bottom"),
            FashionCandidateItem(id=SHOE_FLAT, engine_bucket="shoe"),
            FashionCandidateItem(id=SHOE_HEEL, engine_bucket="shoe", heel_category="stiletto"),
        ],
        hard_constraints=FashionHardConstraints(
            must_include_item_ids=[TOP],
            no_heels=True,
            locked_item_ids=[BOTTOM],
        ),
    )
    plan = provider.compose(request)
    assert fake_id not in plan.selected_item_ids
    items = {
        TOP: _item(TOP, category="tops", name="tee"),
        BOTTOM: _item(BOTTOM, category="bottoms", name="jeans"),
        SHOE_FLAT: _item(SHOE_FLAT, category="shoes", name="sneaker"),
        SHOE_HEEL: _item(SHOE_HEEL, category="shoes", name="pump", heel="stiletto"),
    }
    validation = validate_fashion_selection(
        plan.selected_item_ids,
        items_by_id=items,
        allowed_ids=set(items),
        constraints=request.hard_constraints,
    )
    assert validation.ok
    assert TOP in plan.selected_item_ids
    assert BOTTOM in plan.selected_item_ids
    assert SHOE_HEEL not in plan.selected_item_ids
    with pytest.raises(Exception):
        RemoteFashionProvider().compose(FashionPlanRequest())


def test_deterministic_skips_rejected_look() -> None:
    provider = DeterministicFashionProvider()
    plan = provider.compose(
        FashionPlanRequest(
            candidate_outfit_ids=[[TOP, BOTTOM, SHOE_FLAT], [DRESS, SHOE_FLAT]],
            hard_constraints=FashionHardConstraints(
                rejected_signatures=[[TOP, BOTTOM, SHOE_FLAT]]
            ),
        )
    )
    assert plan.selected_item_ids == [DRESS, SHOE_FLAT]


class _JsonGateway:
    def __init__(self, raw: str) -> None:
        self.raw = raw
        self.requests: list = []

    def complete(self, request):
        self.requests.append(request)
        return self.raw

    def stream(self, request):
        yield self.complete(request)


def test_wrong_fashion_schema_falls_back_to_deterministic() -> None:
    from app.ai.providers.fashion_ollama import OllamaFashionProvider
    from app.ai.providers.exceptions import ProviderResponseError

    garbage = """{"validation_results":{"errors":[],"results":[{"item":"item1","result":"result1"}]},"validation_feedback":[]}"""
    provider = OllamaFashionProvider(_JsonGateway(garbage), model="llama3.2")
    pool, _ = _pool([(TOP, BOTTOM, SHOE_FLAT), (DRESS, SHOE_FLAT)])
    with pytest.raises(ProviderResponseError):
        provider.compose(
            FashionPlanRequest(
                candidate_items=pool.items,
                candidate_outfit_ids=[list(look.item_ids) for look in pool.outfits],
                user_intent="בנה לי לוק להיום",
            )
        )
    planner = OutfitPlanner(provider, fallback_provider=DeterministicFashionProvider(), max_retries=0)
    result = planner.plan(pool=pool, request=FashionPlanRequest())
    assert result.used_fallback
    assert result.candidate is not None
    assert result.candidate.item_ids


def test_john_doe_schema_falls_back_to_deterministic() -> None:
    from app.ai.providers.fashion_ollama import OllamaFashionProvider
    from app.ai.providers.exceptions import ProviderResponseError

    garbage = """{"status":"success","data":{"id":1,"name":"John Doe","email":"john.doe@example.com"}}"""
    provider = OllamaFashionProvider(_JsonGateway(garbage), model="llama3.2")
    pool, _ = _pool([(TOP, BOTTOM, SHOE_FLAT), (DRESS, SHOE_FLAT)])
    with pytest.raises(ProviderResponseError):
        provider.compose(
            FashionPlanRequest(
                candidate_items=pool.items,
                candidate_outfit_ids=[list(look.item_ids) for look in pool.outfits],
                user_intent="בנה לי לוק להיום",
            )
        )
    planner = OutfitPlanner(provider, fallback_provider=DeterministicFashionProvider(), max_retries=0)
    result = planner.plan(pool=pool, request=FashionPlanRequest())
    assert result.used_fallback
    assert result.candidate is not None
    assert result.candidate.item_ids


def test_fashion_payload_is_compact_and_uses_candidate_ids() -> None:
    from app.ai.providers.fashion_ollama import compact_candidate_looks, compact_fashion_payload

    pool, _ = _pool([(TOP, BOTTOM, SHOE_FLAT), (DRESS, SHOE_FLAT)])
    request = FashionPlanRequest(
        candidate_items=pool.items,
        candidate_outfit_ids=[list(look.item_ids) for look in pool.outfits],
        user_intent="Build me an outfit for today",
        response_language="en",
    )
    looks = compact_candidate_looks(request)
    payload = compact_fashion_payload(request, looks)
    encoded = str(payload)
    assert "validation_feedback" not in encoded
    assert "validation_results" not in encoded
    assert "C1" in payload["candidates"]
    assert len(payload["candidates"]) <= 12


def test_pool_from_outfits_bounds_shortlist() -> None:
    items = _wardrobe()
    many = [
        OutfitCandidate(item_ids=(TOP, BOTTOM, SHOE_FLAT), score=float(20 - i), rationale_tags=())
        for i in range(40)
    ]
    pool = pool_from_outfits(many, items)
    assert len(pool.outfits) <= 12

