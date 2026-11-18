"""Tests for explicit user colour constraints in outfit selection."""

from uuid import UUID

from app.ai.intelligence.color_utils import (
    collect_garment_colors,
    garment_matches_requested_color,
    outfit_matches_requested_colors,
)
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


def _item(
    item_id: UUID,
    category: str,
    name: str,
    *,
    color: str,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=color,
        season="autumn",
        occasion="casual",
        tags=["classic"],
    )


class TestColorConstraintParsing:
    """User colour requests are extracted from natural language."""

    def test_extract_red_from_build_me_a_red_outfit(self) -> None:
        constraints = parse_user_outfit_constraints(
            "hii adele build me an red outfit",
            wardrobe_items=[],
        )
        assert constraints.requested_colors == ("red",)


class TestColorFamilyMatching:
    """Colour families match related shades."""

    def test_burgundy_satisfies_red_request(self) -> None:
        assert garment_matches_requested_color(
            garment_colors=collect_garment_colors("burgundy"),
            requested_color="red",
        )

    def test_navy_does_not_satisfy_red_request(self) -> None:
        assert not garment_matches_requested_color(
            garment_colors=collect_garment_colors("navy"),
            requested_color="red",
        )

    def test_outfit_must_include_requested_color(self) -> None:
        assert outfit_matches_requested_colors([("navy",), ("beige",)], ("red",)) is False
        assert outfit_matches_requested_colors([("red",), ("beige",)], ("red",)) is True


class TestRuleBasedEngineColorEnforcement:
    """Engine honours explicit colour requests over generic harmony scoring."""

    def _wardrobe(self, *, dress_color: str) -> WardrobeContext:
        return WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=4),
            wardrobe_items=[
                _item(
                    UUID("11111111-1111-4111-8111-111111111101"),
                    "Dress",
                    "Silk Dress",
                    color=dress_color,
                ),
                _item(
                    UUID("11111111-1111-4111-8111-111111111102"),
                    "Loafers",
                    "Leather Loafers",
                    color="beige",
                ),
                _item(
                    UUID("11111111-1111-4111-8111-111111111103"),
                    "Bag",
                    "Clutch",
                    color="black",
                ),
                _item(
                    UUID("11111111-1111-4111-8111-111111111104"),
                    "Jacket",
                    "Blazer",
                    color="navy",
                ),
            ],
        )

    def test_red_request_selects_red_dress_not_blue(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=5),
            wardrobe_items=[
                _item(
                    UUID("11111111-1111-4111-8111-111111111101"),
                    "Dress",
                    "Blue Sleeveless Dress",
                    color="blue",
                ),
                _item(
                    UUID("11111111-1111-4111-8111-111111111102"),
                    "Dress",
                    "Red Midi Dress",
                    color="red",
                ),
                _item(
                    UUID("11111111-1111-4111-8111-111111111103"),
                    "Loafers",
                    "Nude Heels",
                    color="beige",
                ),
                _item(
                    UUID("11111111-1111-4111-8111-111111111104"),
                    "Bag",
                    "Clutch",
                    color="black",
                ),
                _item(
                    UUID("11111111-1111-4111-8111-111111111105"),
                    "Jacket",
                    "Blazer",
                    color="navy",
                ),
            ],
        )
        engine = RuleBasedOutfitCandidateEngine()
        constraints = parse_user_outfit_constraints(
            "build me a red outfit",
            wardrobe_items=list(wardrobe.wardrobe_items),
        )
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="casual",
            season="autumn",
            style="classic",
            user_constraints=constraints,
            limit=3,
        )
        assert candidates
        items_by_id = {item.id: item for item in wardrobe.wardrobe_items}
        assert candidate_satisfies_constraints(
            candidates[0].item_ids,
            constraints=constraints,
            items_by_id=items_by_id,
        )
        selected_colors = {
            (items_by_id[item_id].color or "").lower()
            for item_id in candidates[0].item_ids
            if item_id in items_by_id
        }
        assert "red" in selected_colors

    def test_red_request_fails_when_wardrobe_has_no_red(self) -> None:
        wardrobe = self._wardrobe(dress_color="blue")
        engine = RuleBasedOutfitCandidateEngine()
        constraints = UserOutfitConstraints(requested_colors=("red",))
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="casual",
            season="autumn",
            style="classic",
            user_constraints=constraints,
            limit=3,
        )
        assert not candidates
        assert engine.last_diagnostics is not None
        assert engine.last_diagnostics.failure_reason == "missing_requested_color"
