from uuid import UUID

from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.recommendation.user_outfit_constraints import (
    UserOutfitConstraints,
    candidate_satisfies_constraints,
)
from app.ai.recommendation.outfit_refinement import parse_outfit_refinement
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    ConversationHistoryEntry,
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)


def _item(
    suffix: str,
    *,
    category: str,
    name: str,
    color: str = "navy",
    metadata: GarmentFashionMetadata | None = None,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID(f"aaaaaaaa-aaaa-4aaa-8aaa-{suffix.rjust(12, '0')}"),
        name=name,
        category=category,
        color=color,
        fashion_metadata=metadata,
        season="autumn",
        occasion="casual",
        tags=[],
    )


def _wardrobe(*items: WardrobeItemContext) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=len(items)),
        wardrobe_items=list(items),
    )


def test_separates_include_shoes_when_wardrobe_has_footwear() -> None:
    top = _item("1", category="Top", name="Silk Blouse")
    bottom = _item("2", category="Trousers", name="Tailored Pants")
    shoe = _item("3", category="Loafers", name="Leather Loafers")
    engine = RuleBasedOutfitCandidateEngine()
    candidate = engine.generate_best(
        wardrobe_context=_wardrobe(top, bottom, shoe),
        occasion="work",
        season="summer",
        style="quiet_luxury",
    )
    assert candidate is not None
    assert set(candidate.item_ids) == {top.id, bottom.id, shoe.id}


def test_no_shoes_in_wardrobe_allows_top_bottom_core() -> None:
    top = _item("1", category="Top", name="Tee")
    bottom = _item("2", category="Jeans", name="Blue Jeans")
    engine = RuleBasedOutfitCandidateEngine()
    candidates = engine.generate_candidates(
        wardrobe_context=_wardrobe(top, bottom),
        occasion="casual",
        season=None,
        style=None,
        limit=5,
    )
    assert candidates
    assert all(top.id in c.item_ids and bottom.id in c.item_ids for c in candidates)
    assert all(len(c.item_ids) == 2 for c in candidates)


def test_dress_does_not_include_conflicting_top() -> None:
    dress = _item("1", category="Dress", name="Black Dress")
    top = _item("2", category="Top", name="White Shirt")
    bottom = _item("3", category="Trousers", name="Navy Pants")
    shoe = _item("4", category="Loafers", name="Tan Loafers")
    engine = RuleBasedOutfitCandidateEngine()
    candidates = engine.generate_candidates(
        wardrobe_context=_wardrobe(dress, top, bottom, shoe),
        occasion="casual",
        season=None,
        style=None,
        limit=8,
    )
    assert candidates
    for candidate in candidates:
        ids = set(candidate.item_ids)
        if dress.id in ids:
            assert top.id not in ids
            assert bottom.id not in ids


def test_must_include_survives_for_each_core_bucket() -> None:
    dress = _item("1", category="Dress", name="Black Dress")
    top = _item("2", category="Top", name="White Shirt")
    bottom = _item("3", category="Trousers", name="Navy Pants")
    shoe = _item("4", category="Loafers", name="Tan Loafers")
    outer = _item("5", category="Blazer", name="Navy Blazer")
    engine = RuleBasedOutfitCandidateEngine()
    for required in (dress, top, bottom, shoe, outer):
        constraints = UserOutfitConstraints(required_item_ids=(required.id,))
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(dress, top, bottom, shoe, outer),
            occasion="casual",
            season="autumn",
            style="classic",
            user_constraints=constraints,
            limit=5,
        )
        assert candidates, f"no candidates for required {required.category}"
        for candidate in candidates:
            assert required.id in candidate.item_ids
            assert candidate_satisfies_constraints(
                candidate.item_ids,
                constraints=constraints,
                items_by_id={item.id: item for item in (dress, top, bottom, shoe, outer)},
            )


def test_must_exclude_never_selected() -> None:
    top = _item("1", category="Top", name="White Shirt")
    bottom = _item("2", category="Trousers", name="Navy Pants")
    shoe = _item("3", category="Loafers", name="Tan Loafers")
    banned = _item("4", category="Sneakers", name="White Sneakers")
    constraints = UserOutfitConstraints(excluded_item_ids=(banned.id,))
    engine = RuleBasedOutfitCandidateEngine()
    candidates = engine.generate_candidates(
        wardrobe_context=_wardrobe(top, bottom, shoe, banned),
        occasion="casual",
        season=None,
        style=None,
        user_constraints=constraints,
        limit=6,
    )
    assert candidates
    assert all(banned.id not in c.item_ids for c in candidates)


def test_no_heels_uses_metadata_not_name() -> None:
    top = _item("1", category="Top", name="Blouse")
    bottom = _item("2", category="Trousers", name="Pants")
    heels = _item(
        "3",
        category="Shoes",
        name="Evening Shoe",
        metadata=GarmentFashionMetadata(engine_bucket="shoe", heel_category="stiletto", shoe_type="heel"),
    )
    flats = _item(
        "4",
        category="Shoes",
        name="Office Shoe",
        metadata=GarmentFashionMetadata(engine_bucket="shoe", heel_category="flat", shoe_type="loafer"),
    )
    constraints = UserOutfitConstraints(no_heels=True)
    engine = RuleBasedOutfitCandidateEngine()
    candidates = engine.generate_candidates(
        wardrobe_context=_wardrobe(top, bottom, heels, flats),
        occasion="work",
        season=None,
        style=None,
        user_constraints=constraints,
        limit=5,
    )
    assert candidates
    for candidate in candidates:
        assert heels.id not in candidate.item_ids
        assert candidate_satisfies_constraints(
            candidate.item_ids,
            constraints=constraints,
            items_by_id={item.id: item for item in (top, bottom, heels, flats)},
        )


def test_change_shoes_locks_other_slots() -> None:
    top = _item("1", category="Top", name="White Shirt")
    bottom = _item("2", category="Trousers", name="Navy Pants")
    loafer = _item("3", category="Loafers", name="Tan Loafers")
    sneaker = _item("4", category="Sneakers", name="White Sneakers")
    items = [top, bottom, loafer, sneaker]
    original = (top.id, bottom.id, loafer.id)
    history = [
        ConversationHistoryEntry(
            role="assistant",
            content="Here is a look.",
            outfit_generated=True,
            generated_outfit_item_ids=list(original),
        )
    ]
    refinement = parse_outfit_refinement(
        "change the shoes",
        history=history,
        wardrobe_items=items,
    )
    assert refinement is not None
    assert top.id in refinement.locked_item_ids
    assert bottom.id in refinement.locked_item_ids
    assert loafer.id not in refinement.locked_item_ids
    constraints = UserOutfitConstraints(
        locked_item_ids=refinement.locked_item_ids,
        excluded_item_ids=refinement.excluded_item_ids,
        refinement=refinement,
    )
    engine = RuleBasedOutfitCandidateEngine()
    candidates = engine.generate_candidates(
        wardrobe_context=_wardrobe(*items),
        occasion="casual",
        season=None,
        style=None,
        user_constraints=constraints,
        limit=5,
    )
    assert candidates
    winner = candidates[0]
    assert top.id in winner.item_ids
    assert bottom.id in winner.item_ids
    assert loafer.id not in winner.item_ids
    assert sneaker.id in winner.item_ids


def test_another_look_excludes_previous_outfit_signature() -> None:
    top_a = _item("1", category="Top", name="White Shirt")
    top_b = _item("5", category="Top", name="Navy Knit")
    bottom_a = _item("2", category="Trousers", name="Navy Pants")
    bottom_b = _item("6", category="Trousers", name="Black Trousers")
    loafer = _item("3", category="Loafers", name="Tan Loafers")
    sneaker = _item("4", category="Sneakers", name="White Sneakers")
    items = [top_a, top_b, bottom_a, bottom_b, loafer, sneaker]
    previous = (top_a.id, bottom_a.id, loafer.id)
    history = [
        ConversationHistoryEntry(
            role="assistant",
            content="Here is a look.",
            outfit_generated=True,
            generated_outfit_item_ids=list(previous),
        )
    ]
    refinement = parse_outfit_refinement(
        "Show me another option.",
        history=history,
        wardrobe_items=items,
    )
    assert refinement is not None
    assert refinement.require_different_outfit is True
    constraints = UserOutfitConstraints(refinement=refinement)
    engine = RuleBasedOutfitCandidateEngine()
    candidates = engine.generate_candidates(
        wardrobe_context=_wardrobe(*items),
        occasion="casual",
        season=None,
        style=None,
        user_constraints=constraints,
        limit=8,
    )
    assert candidates
    previous_set = frozenset(previous)
    assert all(frozenset(candidate.item_ids) != previous_set for candidate in candidates)
    assert frozenset(candidates[0].item_ids) != previous_set
