"""Regression tests for hard constraints and slot-specific refinement."""

from uuid import UUID

from app.ai.recommendation.outfit_refinement import (
    OutfitRefinementContext,
    parse_outfit_refinement,
    refinement_score_adjustment,
)
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.recommendation.user_outfit_constraints import (
    UserOutfitConstraints,
    candidate_satisfies_constraints,
    hard_constraint_failure_reason,
    parse_user_outfit_constraints,
)
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)


def _item(item_id: UUID, category: str, name: str, *, color: str) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=color,
        season="autumn",
        occasion="casual",
        tags=["classic"],
    )


class TestHardConstraintFailClosed:
    """Violating outfits must never be returned when hard constraints are active."""

    def test_no_black_constraint_returns_empty_when_only_black_pieces(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item(UUID("11111111-1111-4111-8111-111111111101"), "Top", "Black Top", color="black"),
                _item(UUID("11111111-1111-4111-8111-111111111102"), "Trousers", "Black Pants", color="black"),
                _item(UUID("11111111-1111-4111-8111-111111111103"), "Loafers", "Black Loafers", color="black"),
            ],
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
        assert engine.last_diagnostics is not None
        assert engine.last_diagnostics.failure_reason == "excluded_color_only"

    def test_only_dresses_constraint_fails_without_dress(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item(UUID("11111111-1111-4111-8111-111111111101"), "Top", "Silk Top", color="ivory"),
                _item(UUID("11111111-1111-4111-8111-111111111102"), "Trousers", "Tailored Pants", color="navy"),
                _item(UUID("11111111-1111-4111-8111-111111111103"), "Loafers", "Loafers", color="beige"),
            ],
        )
        engine = RuleBasedOutfitCandidateEngine()
        constraints = UserOutfitConstraints(only_dresses=True)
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
        assert engine.last_diagnostics.failure_reason == "dress_only_unavailable"

    def test_only_tops_never_invents_missing_bottom(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=2),
            wardrobe_items=[
                _item(UUID("11111111-1111-4111-8111-111111111101"), "Top", "White Blouse", color="white"),
                _item(UUID("11111111-1111-4111-8111-111111111102"), "Top", "Black Tee", color="black"),
            ],
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="casual",
            season="autumn",
            style="classic",
            limit=3,
        )
        assert not candidates
        assert engine.last_diagnostics is not None
        assert engine.last_diagnostics.failure_reason == "no_compatible_bottoms"

    def test_no_bag_does_not_create_unknown_bag_id(self) -> None:
        dress_id = UUID("11111111-1111-4111-8111-111111111101")
        shoe_id = UUID("11111111-1111-4111-8111-111111111102")
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=2),
            wardrobe_items=[
                _item(dress_id, "Dress", "Red Dress", color="red"),
                _item(shoe_id, "Loafers", "Beige Loafers", color="beige"),
            ],
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="casual",
            season="autumn",
            style="classic",
            limit=3,
        )
        assert candidates
        owned_ids = {dress_id, shoe_id}
        for candidate in candidates:
            assert set(candidate.item_ids).issubset(owned_ids)

    def test_required_and_excluded_same_item_reports_direct_conflict(self) -> None:
        item_id = UUID("11111111-1111-4111-8111-111111111101")
        constraints = UserOutfitConstraints(
            required_item_ids=(item_id,),
            excluded_item_ids=(item_id,),
        )
        assert hard_constraint_failure_reason(constraints) == "required_excluded_item_conflict"
        assert not candidate_satisfies_constraints(
            (item_id,),
            constraints=constraints,
            items_by_id={item_id: _item(item_id, "Dress", "Red Dress", color="red")},
        )


class TestExcludedColorMatching:
    """Excluded colours use normalized family matching."""

    def test_burgundy_violates_no_red(self) -> None:
        constraints = UserOutfitConstraints(excluded_colors=("red",))
        items_by_id = {
            UUID("11111111-1111-4111-8111-111111111101"): _item(
                UUID("11111111-1111-4111-8111-111111111101"),
                "Dress",
                "Burgundy Dress",
                color="burgundy",
            ),
        }
        assert not candidate_satisfies_constraints(
            (UUID("11111111-1111-4111-8111-111111111101"),),
            constraints=constraints,
            items_by_id=items_by_id,
        )


class TestSlotSpecificRefinement:
    """Targeted refinements lock non-target pieces."""

    def test_change_only_shoes_detects_target_slot(self) -> None:
        top_id = UUID("11111111-1111-4111-8111-111111111101")
        shoe_id = UUID("11111111-1111-4111-8111-111111111102")
        wardrobe = [
            _item(top_id, "Top", "White Blouse", color="white"),
            _item(shoe_id, "Loafers", "Nude Heels", color="beige"),
        ]
        from app.ai.schemas.wardrobe_context import ConversationHistoryEntry

        history = [
            ConversationHistoryEntry(
                role="assistant",
                content="Here is your look.",
                outfit_generated=True,
                generated_outfit_item_ids=(top_id, shoe_id),
            ),
        ]
        refinement = parse_outfit_refinement(
            "change only the shoes",
            history=history,
            wardrobe_items=wardrobe,
        )
        assert refinement is not None
        assert refinement.target_slots == ("shoes",)
        assert top_id in refinement.locked_item_ids
        assert shoe_id not in refinement.locked_item_ids
        assert refinement.require_different_outfit is False

    def test_locked_items_score_higher_than_full_rebuild(self) -> None:
        top_id = UUID("11111111-1111-4111-8111-111111111101")
        old_shoe = UUID("11111111-1111-4111-8111-111111111102")
        new_shoe = UUID("11111111-1111-4111-8111-111111111103")
        refinement = OutfitRefinementContext(
            base_item_ids=(top_id, old_shoe),
            refinement_kind="swap",
            target_slots=("shoes",),
            locked_item_ids=(top_id,),
            require_different_outfit=False,
        )
        preserved = refinement_score_adjustment((top_id, new_shoe), refinement=refinement)
        rebuilt = refinement_score_adjustment((new_shoe,), refinement=refinement)
        assert preserved > rebuilt

    def test_excluded_colors_from_current_message_only(self) -> None:
        from app.ai.schemas.wardrobe_context import ConversationHistoryEntry

        constraints = parse_user_outfit_constraints(
            "build me a navy outfit",
            wardrobe_items=[],
            history=[
                ConversationHistoryEntry(
                    role="user",
                    content="no black please",
                ),
            ],
        )
        assert constraints.excluded_colors == ()
