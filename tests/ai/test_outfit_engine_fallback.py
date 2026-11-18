"""Tests for outfit engine graceful fallback behavior."""

from uuid import UUID

from app.ai.recommendation.outfit_validator import validate_outfit_structure
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.recommendation.user_outfit_constraints import UserOutfitConstraints
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)


def _item(item_id: UUID, *, category: str, name: str, color: str = "navy") -> WardrobeItemContext:
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=color,
        season="autumn",
        occasion="casual",
        tags=["classic"],
    )


def _wardrobe(*items: WardrobeItemContext) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=len(items)),
        wardrobe_items=list(items),
    )


class TestOutfitEngineFallback:
    """Engine returns the best available outfit instead of failing early."""

    def test_structural_fallback_ranks_top_bottom_without_shoes(self) -> None:
        top = _item(UUID("11111111-1111-4111-8111-111111111101"), category="Tops", name="Silk Top")
        bottom = _item(UUID("11111111-1111-4111-8111-111111111102"), category="Trousers", name="Tailored Pants")
        engine = RuleBasedOutfitCandidateEngine()
        candidate = engine.generate_best(
            wardrobe_context=_wardrobe(top, bottom),
            occasion="work",
            season="autumn",
            style="classic",
        )
        assert candidate is not None
        assert set(candidate.item_ids) == {top.id, bottom.id}
        diagnostics = engine.last_diagnostics
        assert diagnostics is not None
        assert diagnostics.compromise_reasons == ("missing_footwear",)

    def test_complete_outfit_request_fails_without_footwear(self) -> None:
        top = _item(UUID("22222222-2222-4222-8222-222222222201"), category="Tops", name="Silk Top")
        bottom = _item(UUID("22222222-2222-4222-8222-222222222202"), category="Trousers", name="Tailored Pants")
        engine = RuleBasedOutfitCandidateEngine()
        constraints = UserOutfitConstraints(require_complete_outfit=True)
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(top, bottom),
            occasion="work",
            season="autumn",
            style="classic",
            user_constraints=constraints,
            limit=3,
        )
        assert not candidates
        diagnostics = engine.last_diagnostics
        assert diagnostics is not None
        assert diagnostics.primary_failure_reason() in {"missing_footwear", "no_compatible_shoes"}

    def test_validator_allows_top_bottom_without_shoes_by_default(self) -> None:
        top = _item(UUID("33333333-3333-4333-8333-333333333301"), category="Tops", name="Blouse")
        bottom = _item(UUID("33333333-3333-4333-8333-333333333302"), category="Skirts", name="Skirt")
        valid, reasons = validate_outfit_structure((top, bottom), require_footwear=False)
        assert valid, reasons

    def test_hard_constraint_still_fails_when_impossible(self) -> None:
        wardrobe = _wardrobe(
            _item(UUID("44444444-4444-4444-8444-444444444401"), category="Tops", name="Black Top", color="black"),
            _item(UUID("44444444-4444-4444-8444-444444444402"), category="Trousers", name="Black Pants", color="black"),
            _item(UUID("44444444-4444-4444-8444-444444444403"), category="Loafers", name="Black Loafers", color="black"),
        )
        engine = RuleBasedOutfitCandidateEngine()
        constraints = UserOutfitConstraints(excluded_colors=("black",))
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="casual",
            season="autumn",
            style="classic",
            user_constraints=constraints,
            limit=3,
        )
        assert not candidates
        diagnostics = engine.last_diagnostics
        assert diagnostics is not None
        assert diagnostics.failure_reason == "excluded_color_only"
