from uuid import UUID

from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.recommendation.user_outfit_constraints import (
    UserOutfitConstraints,
    candidate_satisfies_constraints,
    parse_user_outfit_constraints,
)
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.styling.personalization import PreferenceSignal, color_delta_from_profile, color_score_adjustment


def _item(item_id: str, category: str, name: str, color: str) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID(item_id),
        name=name,
        category=category,
        color=color,
        season="autumn",
        occasion="casual",
        tags=[],
    )


def test_hebrew_red_item_phrase_locks_unique_red() -> None:
    dress = _item("11111111-1111-4111-8111-111111111101", "Dress", "Black Dress", "black")
    shoes = _item("11111111-1111-4111-8111-111111111104", "Sneakers", "Red Sneakers", "red")
    parsed = parse_user_outfit_constraints(
        "אוקיי תבני לי לוק עם הפריט האדום",
        wardrobe_items=[dress, shoes],
    )
    assert shoes.id in parsed.required_item_ids
    assert parsed.requested_colors == ("red",)
    dress = _item("11111111-1111-4111-8111-111111111101", "Dress", "Black Dress", "black")
    top = _item("11111111-1111-4111-8111-111111111102", "Top", "White Shirt", "white")
    pants = _item("11111111-1111-4111-8111-111111111103", "Trousers", "Navy Pants", "navy")
    shoes = _item("11111111-1111-4111-8111-111111111104", "Loafers", "Tan Loafers", "beige")
    parsed = parse_user_outfit_constraints(
        "תבני לי לוק",
        wardrobe_items=[dress, top, pants, shoes],
        extra_required_item_ids=(dress.id,),
    )
    assert dress.id in parsed.required_item_ids
    wardrobe = WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=4),
        wardrobe_items=[dress, top, pants, shoes],
    )
    engine = RuleBasedOutfitCandidateEngine()
    candidates = engine.generate_candidates(
        wardrobe_context=wardrobe,
        occasion="casual",
        season="autumn",
        style="classic",
        user_constraints=parsed,
        limit=3,
    )
    assert candidates
    for candidate in candidates:
        assert dress.id in candidate.item_ids
        assert candidate_satisfies_constraints(
            candidate.item_ids,
            constraints=parsed,
            items_by_id={item.id: item for item in [dress, top, pants, shoes]},
        )


def test_one_dislike_is_weak_personalization() -> None:
    weak = [PreferenceSignal("color", "black", "avoid", 0.2, 1)]
    strong = [PreferenceSignal("color", "black", "avoid", 0.6, 3)]
    assert abs(color_score_adjustment("black", weak)) < abs(color_score_adjustment("black", strong))
    assert color_score_adjustment("black", weak) == -0.12
    assert color_score_adjustment("navy", weak) == 0.0
    four = [PreferenceSignal("color", "black", "avoid", 0.8, 4)]
    assert color_score_adjustment("black", four) == -0.36
    mixed = [
        PreferenceSignal("color", "black", "prefer", 0.4, 2),
        PreferenceSignal("color", "black", "avoid", 0.2, 1),
    ]
    assert color_score_adjustment("black", mixed) == 0.12
    from app.ai.preference_learning.schemas import PreferenceSignal as ProfileSignal, UserPreferenceProfile

    profile = UserPreferenceProfile(
        favorite_colors=[ProfileSignal(value="navy", confidence=0.4, evidence_count=1)],
        disliked_colors=[ProfileSignal(value="red", confidence=0.8, evidence_count=3)],
    )
    delta = color_delta_from_profile(profile)
    assert delta["navy"] == 0.12
    assert delta["red"] == -0.36
    assert all(-0.4 <= value <= 0.4 for value in delta.values())


def test_liked_color_evidence_changes_item_ranking() -> None:
    from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_item

    burgundy = _item("11111111-1111-4111-8111-111111111201", "Dress", "Burgundy Dress", "burgundy")
    black = _item("11111111-1111-4111-8111-111111111202", "Dress", "Black Dress", "black")
    before_burgundy = score_item(burgundy, OutfitScoringContext())
    before_black = score_item(black, OutfitScoringContext())
    after = OutfitScoringContext(color_preference_delta={"burgundy": 0.36})
    assert score_item(burgundy, after) - before_burgundy > score_item(black, after) - before_black
    assert score_item(burgundy, after) > before_burgundy
