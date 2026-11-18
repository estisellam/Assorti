from uuid import UUID

from app.ai.recommendation.outfit_follow_up import FollowUpKind, classify_outfit_follow_up
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_item_breakdown
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeItemContext
from app.ai.services.hebrew_style_answer import style_answer_needs_fallback


def test_hebrew_shoe_swap_is_replace_slot_not_missing_slot() -> None:
    dress = WardrobeItemContext(
        id=UUID("11111111-1111-4111-8111-111111111201"),
        name="Pink Dress",
        category="Dress",
        color="pink",
    )
    shoes = WardrobeItemContext(
        id=UUID("11111111-1111-4111-8111-111111111202"),
        name="Red Sneakers",
        category="Sneakers",
        color="red",
    )
    history = [
        ConversationHistoryEntry(
            role="assistant",
            content="look",
            outfit_generated=True,
            generated_outfit_item_ids=[dress.id, shoes.id],
        )
    ]
    follow_up = classify_outfit_follow_up(
        "תחליפי רק את הנעליים",
        active_outfit=None,
        history=history,
        wardrobe_items=[dress, shoes],
    )
    assert follow_up.kind == FollowUpKind.REPLACE_SLOT
    assert follow_up.completion_request is not None
    assert follow_up.completion_request.replace_existing is True


def test_score_item_breakdown_exposes_personal_preference() -> None:
    item = WardrobeItemContext(
        id=UUID("11111111-1111-4111-8111-111111111203"),
        name="Green Knit",
        category="Top",
        color="green",
        occasion="casual",
    )
    parts = score_item_breakdown(
        item,
        OutfitScoringContext(occasion="casual", color_preference_delta={"green": 0.36}),
    )
    assert parts["personal_explicit_preference"] == 0.36
    assert "occasion" in parts


def test_engine_shoe_swap_keeps_locked_dress() -> None:
    from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
    from app.ai.recommendation.user_outfit_constraints import UserOutfitConstraints
    from app.ai.recommendation.outfit_refinement import OutfitRefinementContext
    from app.ai.schemas.intent import AdelleIntent
    from app.ai.schemas.wardrobe_context import UserPreferencesContext, WardrobeContext, WardrobeSummary

    dress = WardrobeItemContext(
        id=UUID("11111111-1111-4111-8111-111111111301"),
        name="Pink Dress",
        category="Dress",
        color="pink",
        occasion="party",
    )
    red = WardrobeItemContext(
        id=UUID("11111111-1111-4111-8111-111111111302"),
        name="Red Sneakers",
        category="Sneakers",
        color="red",
        occasion="casual",
    )
    white = WardrobeItemContext(
        id=UUID("11111111-1111-4111-8111-111111111303"),
        name="White Sneakers",
        category="Sneakers",
        color="white",
        occasion="casual",
    )
    bag = WardrobeItemContext(
        id=UUID("11111111-1111-4111-8111-111111111304"),
        name="Burgundy Bag",
        category="Handbags",
        color="burgundy",
        occasion="party",
    )
    constraints = UserOutfitConstraints(
        locked_item_ids=(dress.id, bag.id),
        excluded_item_ids=(red.id,),
        refinement=OutfitRefinementContext(
            base_item_ids=(dress.id, red.id, bag.id),
            refinement_kind="swap",
            target_slots=("shoes",),
            locked_item_ids=(dress.id, bag.id),
            excluded_item_ids=(red.id,),
            require_different_outfit=False,
        ),
    )
    wardrobe = WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=4),
        wardrobe_items=[dress, red, white, bag],
    )
    candidates = RuleBasedOutfitCandidateEngine().generate_candidates(
        wardrobe_context=wardrobe,
        occasion="party",
        season=None,
        style=None,
        user_constraints=constraints,
        limit=5,
    )
    assert candidates
    for candidate in candidates:
        assert dress.id in candidate.item_ids
        assert bag.id in candidate.item_ids
    assert any(white.id in candidate.item_ids for candidate in candidates)
    assert style_answer_needs_fallback(
        '{"assistant_message":"ok","recommended_item_ids":[]}',
        user_message="What colors work with red?",
    )
    assert style_answer_needs_fallback("John Doe wore navy.", user_message="What colors work with red?")
    assert not style_answer_needs_fallback(
        "Red pairs well with black, navy, and white.",
        user_message="What colors work with red?",
    )
