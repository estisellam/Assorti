from types import SimpleNamespace
from uuid import UUID

from app.ai.preference_learning.schemas import PreferenceSignal, UserPreferenceProfile
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_item
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.styling.personalization import (
    PreferenceSignal as LearnedSignal,
    color_delta_from_profile,
    color_score_adjustment,
    signals_from_events,
)


def _item(suffix: str, category: str, name: str, color: str) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID(f"11111111-1111-4111-8111-{suffix}"),
        name=name,
        category=category,
        color=color,
        season="autumn",
        occasion="casual",
        tags=[],
    )


def _wardrobe(profile: UserPreferenceProfile | None = None) -> WardrobeContext:
    items = [
        _item("111111111101", "Top", "Green Knit", "green"),
        _item("111111111102", "Top", "Navy Knit", "navy"),
        _item("111111111103", "Trousers", "Blue Jeans", "blue"),
        _item("111111111104", "Sneakers", "White Sneakers", "white"),
        _item("111111111105", "Sneakers", "Red Sneakers", "red"),
    ]
    context = WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=len(items)),
        wardrobe_items=items,
    )
    context.user_preference_profile = profile
    return context


def test_explicit_color_preference_changes_item_scores() -> None:
    green = _item("111111111101", "Top", "Green Knit", "green")
    navy = _item("111111111102", "Top", "Navy Knit", "navy")
    neutral = OutfitScoringContext(occasion="casual")
    preferred = OutfitScoringContext(
        occasion="casual",
        color_preference_delta={"green": 0.36},
    )
    disliked = OutfitScoringContext(
        occasion="casual",
        color_preference_delta={"green": -0.36},
    )
    assert score_item(green, preferred) > score_item(green, neutral)
    assert score_item(green, disliked) < score_item(green, neutral)
    assert score_item(navy, preferred) == score_item(navy, neutral)


def test_controlled_ab_ranking_moves_with_personal_brain() -> None:
    engine = RuleBasedOutfitCandidateEngine()
    neutral = engine.generate_candidates(
        wardrobe_context=_wardrobe(),
        occasion="casual",
        season="autumn",
        style=None,
        limit=5,
    )
    liked_green = UserPreferenceProfile(
        favorite_colors=[PreferenceSignal(value="green", confidence=0.8, evidence_count=3)]
    )
    preferred = engine.generate_candidates(
        wardrobe_context=_wardrobe(liked_green),
        occasion="casual",
        season="autumn",
        style=None,
        limit=5,
    )
    assert neutral and preferred
    green_id = UUID("11111111-1111-4111-8111-111111111101")
    def _green_score(cands):
        return next((c.score for c in cands if green_id in c.item_ids), None)

    assert _green_score(preferred) is not None
    assert _green_score(neutral) is not None
    assert _green_score(preferred) >= _green_score(neutral)


def test_favorite_not_exposure_and_caps() -> None:
    shown_only = []
    assert signals_from_events(shown_only) == []
    heart = SimpleNamespace(event_type="OUTFIT_SAVED", context={"primary_color": "green"})
    liked = signals_from_events([heart])
    assert liked[0].direction == "prefer"
    assert liked[0].value == "green"
    many = [LearnedSignal("color", "green", "prefer", 0.9, 20)]
    assert color_score_adjustment("green", many) == 0.36
    profile = UserPreferenceProfile(
        favorite_colors=[PreferenceSignal(value="green", confidence=0.9, evidence_count=20)]
    )
    assert color_delta_from_profile(profile)["green"] == 0.36
