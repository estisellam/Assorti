"""Regression tests for outfit engine wardrobe completeness bugs."""

from uuid import UUID

import pytest

from app.ai.intelligence.color_utils import is_colorful_garment
from app.ai.intelligence.inference import is_statement_candidate
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_item
from app.ai.recommendation.outfit_validator import category_bucket, validate_outfit
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    ConversationHistoryEntry,
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)


def _item(
    item_id: UUID,
    *,
    category: str,
    name: str,
    color: str = "black",
    season: str | None = None,
    occasion: str | None = None,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=color,
        season=season,
        occasion=occasion,
        tags=[],
    )


def _wardrobe(*items: WardrobeItemContext, history: list[ConversationHistoryEntry] | None = None) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=len(items)),
        wardrobe_items=list(items),
        conversation_history=history or [],
    )


class TestColorfulGarmentDetection:
    """Colorful wardrobe pieces must contribute to scoring."""

    @pytest.mark.parametrize(
        "color",
        ["Red", "Fuchsia", "Pink", "Orange", "Yellow", "Emerald", "Cobalt", "Purple"],
    )
    def test_colorful_colors_are_detected(self, color: str) -> None:
        assert is_colorful_garment(color)
        assert is_statement_candidate(name=f"{color} Dress", category="Dresses", color=color)

    def test_red_dress_scores_higher_for_colorful_request(self) -> None:
        red_dress = _item(
            UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
            category="Dresses",
            name="Red Dress",
            color="Red",
            occasion="Everyday",
        )
        navy_top = _item(
            UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
            category="Tops",
            name="Navy Tee",
            color="Navy",
        )
        colorful_context = OutfitScoringContext(style="colorful", creativity_level=4)
        neutral_context = OutfitScoringContext(style="minimal", creativity_level=2)
        assert score_item(red_dress, colorful_context) > score_item(navy_top, colorful_context)
        assert score_item(red_dress, colorful_context) > score_item(red_dress, neutral_context)


class TestDressCompleteness:
    """Dresses must satisfy the core garment requirement."""

    def test_dress_only_outfit_is_valid(self) -> None:
        dress = _item(
            UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc"),
            category="Dresses",
            name="Red Dress",
            color="Red",
        )
        valid, reasons = validate_outfit((dress,), context=OutfitScoringContext(style="colorful"))
        assert valid, reasons

    def test_engine_builds_dress_only_candidate_without_shoes(self) -> None:
        dress_one = _item(
            UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd"),
            category="Dresses",
            name="Red Dress",
            color="Red",
            occasion="Everyday",
        )
        dress_two = _item(
            UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"),
            category="Dresses",
            name="Fuchsia Dress",
            color="Fuchsia",
            occasion="Evening",
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(dress_one, dress_two),
            occasion="evening",
            season=None,
            style="colorful",
            limit=3,
        )
        assert candidates
        assert any(len(candidate.item_ids) == 1 for candidate in candidates)
        assert engine.last_diagnostics is not None
        assert engine.last_diagnostics.bucket_counts.get("dress") == 2

    def test_red_dress_with_shoes_builds_colorful_full_look(self) -> None:
        dress = _item(
            UUID("11111111-1111-4111-8111-111111111101"),
            category="Dresses",
            name="Red Dress",
            color="Red",
            occasion="Everyday",
        )
        heels = _item(
            UUID("11111111-1111-4111-8111-111111111102"),
            category="Heels",
            name="Black Heels",
            color="Black",
            occasion="Evening",
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(dress, heels),
            occasion="evening",
            season=None,
            style="colorful",
            limit=3,
        )
        assert candidates
        assert dress.id in candidates[0].item_ids

    def test_follow_up_full_look_after_colorful_context(self) -> None:
        dress = _item(
            UUID("22222222-2222-4222-8222-222222222201"),
            category="Dresses",
            name="Red Dress",
            color="Red",
        )
        heels = _item(
            UUID("22222222-2222-4222-8222-222222222202"),
            category="Pumps",
            name="Nude Pumps",
            color="Nude",
        )
        history = [
            ConversationHistoryEntry(
                role="user",
                content="Build a very attention-grabbing and colorful look.",
            ),
            ConversationHistoryEntry(
                role="assistant",
                content="I'd love to. What are we dressing for today?",
            ),
            ConversationHistoryEntry(
                role="user",
                content="Evening dinner",
            ),
        ]
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(dress, heels, history=history),
            occasion="evening",
            season=None,
            style="colorful",
            limit=3,
        )
        assert candidates
        assert category_bucket("Pumps") == "shoe"

    def test_vacation_party_statement_red_dresses_always_build(self) -> None:
        red_one = _item(
            UUID("55555555-5555-4555-8555-555555555501"),
            category="Dresses",
            name="Red Dress",
            color="Red",
            occasion="Everyday",
        )
        red_two = _item(
            UUID("55555555-5555-4555-8555-555555555502"),
            category="Dresses",
            name="Fuchsia Gown",
            color="Fuchsia",
            occasion="Evening",
        )
        engine = RuleBasedOutfitCandidateEngine()
        wardrobe = _wardrobe(red_one, red_two)
        for occasion, style in (
            ("vacation", "statement"),
            ("party", "bold"),
            ("evening", "colorful"),
        ):
            candidate = engine.generate_best(
                wardrobe_context=wardrobe,
                occasion=occasion,
                season="summer",
                style=style,
            )
            assert candidate is not None, f"expected outfit for {occasion}/{style}"
            assert any(item_id in {red_one.id, red_two.id} for item_id in candidate.item_ids)

    def test_casual_wardrobe_items_work_for_work_and_wedding(self) -> None:
        top = _item(
            UUID("44444444-4444-4444-8444-444444444401"),
            category="Tops",
            name="Navy Tee",
            color="Navy",
            occasion="Casual",
        )
        bottom = _item(
            UUID("44444444-4444-4444-8444-444444444402"),
            category="Trousers",
            name="Beige Chinos",
            color="Beige",
            occasion="Casual",
        )
        shoe = _item(
            UUID("44444444-4444-4444-8444-444444444403"),
            category="Sneakers",
            name="White Sneakers",
            color="White",
            occasion="Casual",
        )
        engine = RuleBasedOutfitCandidateEngine()
        wardrobe = _wardrobe(top, bottom, shoe)

        work_candidate = engine.generate_best(
            wardrobe_context=wardrobe,
            occasion="work",
            season="summer",
            style="quiet_luxury",
        )
        assert work_candidate is not None

        wedding_candidate = engine.generate_best(
            wardrobe_context=wardrobe,
            occasion="wedding",
            season="summer",
            style="old_money",
        )
        assert wedding_candidate is not None


class TestOutfitEngineDiagnostics:
    """Engine must expose deterministic rejection reasons."""

    def test_top_bottom_without_shoes_returns_best_available_outfit(self) -> None:
        top = _item(
            UUID("33333333-3333-4333-8333-333333333301"),
            category="Tops",
            name="Silk Blouse",
            color="Ivory",
        )
        bottom = _item(
            UUID("33333333-3333-4333-8333-333333333302"),
            category="Skirts",
            name="Neutral Skirt",
            color="Beige",
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(top, bottom),
            occasion="work",
            season="spring",
            style="classic",
            limit=3,
        )
        assert candidates
        assert {top.id, bottom.id} == set(candidates[0].item_ids)
        assert engine.last_diagnostics is not None
        assert engine.last_diagnostics.candidates_accepted >= 1
        assert "missing_footwear_compromise" in candidates[0].rationale_tags

    def test_rejection_samples_include_piece_names_and_rules(self) -> None:
        from app.ai.recommendation.outfit_engine_diagnostics import OutfitEngineDiagnostics

        diagnostics = OutfitEngineDiagnostics()
        diagnostics.record_candidate_rejection(
            ("conflicting_core_garments",),
            piece_names=("Red Dress", "White Blouse", "Navy Pants"),
        )
        assert diagnostics.candidate_rejection_samples
        sample = diagnostics.candidate_rejection_samples[0]
        assert "Red Dress" in sample.piece_names
        assert sample.reasons == ("conflicting_core_garments",)
