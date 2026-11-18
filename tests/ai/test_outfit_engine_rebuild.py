"""Tests for rebuilt outfit engine scoring, validation, and diversity."""

from uuid import UUID

from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.schemas.garment_metadata import GarmentFashionMetadata, ScoredValue
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    ConversationHistoryEntry,
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)


def _metadata(
    *,
    seasons: list[str] | None = None,
    occasions: list[str] | None = None,
    styles: list[str] | None = None,
    primary_color: str = "black",
    formality: int = 5,
    statement: bool = False,
) -> GarmentFashionMetadata:
    return GarmentFashionMetadata(
        primary_color=primary_color,
        suitable_seasons=seasons or [],
        occasions=occasions or [],
        style_profiles=[
            ScoredValue(value=style, confidence=0.9) for style in (styles or [])
        ],
        formality_score=formality,
        statement_piece=statement,
    )


def _item(
    item_id: UUID,
    *,
    category: str,
    name: str,
    metadata: GarmentFashionMetadata | None = None,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=metadata.primary_color if metadata else "black",
        fashion_metadata=metadata,
    )


def _wardrobe(*items: WardrobeItemContext, history: list[ConversationHistoryEntry] | None = None) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=len(items)),
        wardrobe_items=list(items),
        conversation_history=history or [],
    )


class TestOutfitEngineScenarios:
    """Scenario coverage for occasion, season, and style requests."""

    def test_summer_casual_selects_warm_weather_pieces(self) -> None:
        top = _item(
            UUID("11111111-1111-4111-8111-111111111101"),
            category="Top",
            name="Linen Shirt",
            metadata=_metadata(seasons=["summer"], occasions=["everyday"], styles=["casual"]),
        )
        bottom = _item(
            UUID("11111111-1111-4111-8111-111111111102"),
            category="Shorts",
            name="White Shorts",
            metadata=_metadata(seasons=["summer"], occasions=["everyday"], styles=["casual"]),
        )
        shoes = _item(
            UUID("11111111-1111-4111-8111-111111111103"),
            category="Slides",
            name="Black Slides",
            metadata=_metadata(seasons=["summer"], occasions=["everyday"], styles=["casual"]),
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidate = engine.generate_best(
            wardrobe_context=_wardrobe(top, bottom, shoes),
            occasion="casual",
            season="summer",
            style="casual",
        )
        assert candidate is not None
        assert set(candidate.item_ids) == {top.id, bottom.id, shoes.id}

    def test_wedding_prefers_formal_pieces(self) -> None:
        dress = _item(
            UUID("22222222-2222-4222-8222-222222222201"),
            category="Dress",
            name="Silk Midi Dress",
            metadata=_metadata(
                seasons=["spring", "summer"],
                occasions=["wedding", "formal event"],
                styles=["elegant"],
                formality=9,
            ),
        )
        heels = _item(
            UUID("22222222-2222-4222-8222-222222222202"),
            category="Heels",
            name="Nude Pumps",
            metadata=_metadata(
                occasions=["wedding", "formal event"],
                styles=["elegant"],
                formality=9,
            ),
        )
        sneakers = _item(
            UUID("22222222-2222-4222-8222-222222222203"),
            category="Sneakers",
            name="White Sneakers",
            metadata=_metadata(occasions=["everyday"], formality=2),
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidate = engine.generate_best(
            wardrobe_context=_wardrobe(dress, heels, sneakers),
            occasion="wedding",
            season="spring",
            style="elegant",
        )
        assert candidate is not None
        assert heels.id in candidate.item_ids
        assert sneakers.id not in candidate.item_ids

    def test_old_money_style_scores_quiet_luxury_pieces(self) -> None:
        top = _item(
            UUID("33333333-3333-4333-8333-333333333301"),
            category="Knit",
            name="Cashmere Sweater",
            metadata=_metadata(styles=["old money", "quiet luxury"], formality=7),
        )
        bottom = _item(
            UUID("33333333-3333-4333-8333-333333333302"),
            category="Trousers",
            name="Tailored Trousers",
            metadata=_metadata(styles=["old money"], formality=7),
        )
        shoes = _item(
            UUID("33333333-3333-4333-8333-333333333303"),
            category="Loafers",
            name="Leather Loafers",
            metadata=_metadata(styles=["old money"], formality=7),
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidate = engine.generate_best(
            wardrobe_context=_wardrobe(top, bottom, shoes),
            occasion="dinner",
            season="autumn",
            style="old_money",
        )
        assert candidate is not None
        assert set(candidate.item_ids) == {top.id, bottom.id, shoes.id}

    def test_avoids_recently_suggested_combination(self) -> None:
        top_a = _item(
            UUID("44444444-4444-4444-8444-444444444401"),
            category="Top",
            name="Top A",
            metadata=_metadata(styles=["minimalist"]),
        )
        top_b = _item(
            UUID("44444444-4444-4444-8444-444444444402"),
            category="Top",
            name="Top B",
            metadata=_metadata(styles=["minimalist"]),
        )
        bottom = _item(
            UUID("44444444-4444-4444-8444-444444444403"),
            category="Trousers",
            name="Trousers",
            metadata=_metadata(styles=["minimalist"]),
        )
        shoes = _item(
            UUID("44444444-4444-4444-8444-444444444404"),
            category="Loafers",
            name="Loafers",
            metadata=_metadata(styles=["minimalist"]),
        )
        history = [
            ConversationHistoryEntry(
                role="assistant",
                content="Here is your look.",
                outfit_generated=True,
                generated_outfit_item_ids=[top_a.id, bottom.id, shoes.id],
            )
        ]
        engine = RuleBasedOutfitCandidateEngine()
        candidate = engine.generate_best(
            wardrobe_context=_wardrobe(top_a, top_b, bottom, shoes, history=history),
            occasion="work",
            season="autumn",
            style="minimalist",
        )
        assert candidate is not None
        assert top_a.id not in candidate.item_ids or top_b.id in candidate.item_ids
