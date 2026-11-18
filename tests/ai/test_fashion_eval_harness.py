"""Offline Fashion Brain evaluation harness. No live Ollama."""

from __future__ import annotations

from uuid import UUID, uuid4

from app.ai.providers.fashion import FashionHardConstraints, FashionPlanRequest
from app.ai.providers.fashion_deterministic import DeterministicFashionProvider
from app.ai.recommendation.candidate_retrieval import pool_from_outfits
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.outfit_planner import OutfitPlanner
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.styling.styling_context import StylingContext


def _item(
    n: int,
    *,
    category: str,
    color: str,
    name: str,
    heel: str | None = None,
    bucket: str | None = None,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID(f"bbbbbbbb-bbbb-4bbb-8bbb-{n:012d}"),
        name=name,
        category=category,
        color=color,
        fashion_metadata=GarmentFashionMetadata(
            engine_bucket=bucket or category.lower(),
            primary_color=color,
            heel_category=heel,
        ),
    )


def fixture_wardrobe() -> list[WardrobeItemContext]:
    return [
        _item(1, category="Top", color="ivory", name="Ivory knit", bucket="top"),
        _item(2, category="Top", color="black", name="Black tee", bucket="top"),
        _item(3, category="Trousers", color="black", name="Black trousers", bucket="bottom"),
        _item(4, category="Skirt", color="navy", name="Navy midi", bucket="bottom"),
        _item(5, category="Dress", color="burgundy", name="Burgundy midi", bucket="dress"),
        _item(6, category="Shoes", color="black", name="Black flats", heel="flat", bucket="shoe"),
        _item(7, category="Shoes", color="red", name="Red sneakers", heel="flat", bucket="shoe"),
        _item(8, category="Shoes", color="black", name="Black heels", heel="stiletto", bucket="shoe"),
        _item(9, category="Bag", color="cream", name="Cream bag", bucket="bag"),
    ]


SCENARIOS = (
    ("casual everyday", "בנה לי לוק להיום", None, False, None),
    ("no_heels", "בלי עקבים", None, True, None),
    ("must_include_sneaker", "לוק עם הנעליים האדומות", None, False, 7),
    ("work", "לוק לעבודה", "work", False, None),
)


def _wardrobe_context(items: list[WardrobeItemContext]) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=len(items)),
        wardrobe_items=items,
    )


def evaluate_scenario(name: str, message: str, occasion: str | None, no_heels: bool, must_n: int | None) -> dict[str, object]:
    items = fixture_wardrobe()
    items_by_id = {item.id: item for item in items}
    required = (items[must_n - 1].id,) if must_n else ()
    engine = RuleBasedOutfitCandidateEngine()
    from app.ai.recommendation.user_outfit_constraints import UserOutfitConstraints

    constraints = UserOutfitConstraints(no_heels=no_heels, required_item_ids=required)
    candidates = engine.generate_candidates(
        wardrobe_context=_wardrobe_context(items),
        occasion=occasion,
        season=None,
        style=None,
        user_constraints=constraints,
        limit=12,
    )
    pool = pool_from_outfits(candidates, items_by_id)
    planner = OutfitPlanner(DeterministicFashionProvider(), fallback_provider=DeterministicFashionProvider())
    request = FashionPlanRequest(
        styling_context=StylingContext(occasion=occasion, no_heels=no_heels, must_include_item_ids=list(required)),
        hard_constraints=FashionHardConstraints(no_heels=no_heels, must_include_item_ids=list(required)),
        user_intent=message,
        candidate_items=pool.items,
        candidate_outfit_ids=[list(look.item_ids) for look in pool.outfits],
    )
    result = planner.plan(pool=pool, request=request)
    ids = list(result.candidate.item_ids) if result.candidate else []
    return {
        "name": name,
        "valid": result.candidate is not None,
        "shortlist": len(pool.outfits),
        "selected": [str(item_id) for item_id in ids],
        "has_required": all(item_id in ids for item_id in required),
        "no_heels_ok": not no_heels
        or all(
            (items_by_id[item_id].fashion_metadata or GarmentFashionMetadata()).heel_category != "stiletto"
            for item_id in ids
            if item_id in items_by_id
        ),
    }


def test_eval_harness_scenarios_are_structurally_valid() -> None:
    for name, message, occasion, no_heels, must_n in SCENARIOS:
        report = evaluate_scenario(name, message, occasion, no_heels, must_n)
        assert report["valid"], report
        assert int(report["shortlist"]) <= 12
        if must_n:
            assert report["has_required"]
        if no_heels:
            assert report["no_heels_ok"]
