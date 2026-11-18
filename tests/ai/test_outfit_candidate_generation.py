"""Tests for outfit engine candidate generation."""

from uuid import UUID

from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)


def _item(item_id: UUID, category: str, name: str) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color="navy",
        season="autumn",
        occasion="work",
        tags=["quiet_luxury"],
    )


class TestOutfitCandidateGeneration:
    """Engine returns multiple ranked candidates."""

    def test_generate_candidates_returns_up_to_limit(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=6),
            wardrobe_items=[
                _item(UUID("11111111-1111-4111-8111-111111111101"), "Top", "Silk Blouse"),
                _item(UUID("11111111-1111-4111-8111-111111111102"), "Top", "Knit Top"),
                _item(UUID("11111111-1111-4111-8111-111111111103"), "Trousers", "Tailored Pants"),
                _item(UUID("11111111-1111-4111-8111-111111111104"), "Trousers", "Wide Trousers"),
                _item(UUID("11111111-1111-4111-8111-111111111105"), "Loafers", "Leather Loafers"),
                _item(UUID("11111111-1111-4111-8111-111111111106"), "Heels", "Nude Heels"),
            ],
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="work",
            season="autumn",
            style="quiet_luxury",
            limit=5,
        )
        assert candidates
        assert len(candidates) <= 5
        assert candidates[0].score >= candidates[-1].score
