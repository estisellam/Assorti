"""Tests for diversity-aware outfit ranking."""

from uuid import UUID

from app.ai.recommendation.outfit_diversity import (
    build_diversity_context,
    compute_diversity_adjustment,
    diversity_penalty,
    exploration_bonus,
    garment_usage_penalty,
    palette_repeat_penalty,
    silhouette_family,
    wants_repeat_outfit,
)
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


def _metadata(*, styles: list[str] | None = None, primary_color: str = "black") -> GarmentFashionMetadata:
    return GarmentFashionMetadata(
        primary_color=primary_color,
        style_profiles=[ScoredValue(value=style, confidence=0.9) for style in (styles or ["classic"])],
        formality_score=6,
    )


def _item(item_id: UUID, *, category: str, name: str, color: str = "black") -> WardrobeItemContext:
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=color,
        fashion_metadata=_metadata(primary_color=color),
    )


class TestDiversitySignals:
    def test_exact_repeat_outfit_is_heavily_penalized(self) -> None:
        ids = (
            UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
            UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
        )
        penalty = diversity_penalty(
            ids,
            (frozenset(ids),),
        )
        assert penalty >= 8.0

    def test_garment_usage_penalty_increases_with_reuse(self) -> None:
        item_id = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
        once = garment_usage_penalty((item_id,), {item_id: 1})
        thrice = garment_usage_penalty((item_id,), {item_id: 3})
        assert thrice > once

    def test_exploration_bonus_rewards_fresh_garments(self) -> None:
        fresh_id = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
        used_id = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
        bonus = exploration_bonus((fresh_id, used_id), {used_id: 2})
        assert bonus > 0.0

    def test_palette_repeat_penalty(self) -> None:
        penalty = palette_repeat_penalty(
            ["navy", "white"],
            (frozenset({"navy", "white"}),),
        )
        assert penalty >= 2.0

    def test_wants_repeat_outfit_detects_explicit_request(self) -> None:
        assert wants_repeat_outfit("Please repeat that look from earlier")
        assert not wants_repeat_outfit("Build me a colorful office outfit")

    def test_repeat_request_skips_diversity_penalties(self) -> None:
        top = _item(
            UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
            category="Dress",
            name="Red Dress",
            color="red",
        )
        shoes = _item(
            UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
            category="Heels",
            name="Black Heels",
            color="black",
        )
        history = [
            ConversationHistoryEntry(
                role="assistant",
                content="Here is your look.",
                outfit_generated=True,
                generated_outfit_item_ids=[top.id, shoes.id],
            )
        ]
        context = build_diversity_context(
            history,
            items_by_id={top.id: top, shoes.id: shoes},
            repeat_requested=True,
        )
        penalty, bonus = compute_diversity_adjustment((top, shoes), context)
        assert penalty == 0.0
        assert bonus == 0.0

    def test_silhouette_family_classifies_dress_only(self) -> None:
        dress = _item(
            UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
            category="Dress",
            name="Slip Dress",
            color="black",
        )
        shoes = _item(
            UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
            category="Heels",
            name="Heels",
            color="black",
        )
        assert silhouette_family((dress, shoes)) == "dress_only"


class TestEngineExploration:
    def test_repeated_office_request_rotates_garments(self) -> None:
        top_a = _item(
            UUID("11111111-1111-4111-8111-111111111101"),
            category="Top",
            name="Silk Blouse",
            color="ivory",
        )
        top_b = _item(
            UUID("11111111-1111-4111-8111-111111111102"),
            category="Top",
            name="Knit Top",
            color="camel",
        )
        bottom_a = _item(
            UUID("22222222-2222-4222-8222-222222222201"),
            category="Trousers",
            name="Tailored Pants",
            color="navy",
        )
        bottom_b = _item(
            UUID("22222222-2222-4222-8222-222222222202"),
            category="Trousers",
            name="Wide Trousers",
            color="grey",
        )
        shoes_a = _item(
            UUID("33333333-3333-4333-8333-333333333301"),
            category="Loafers",
            name="Leather Loafers",
            color="brown",
        )
        shoes_b = _item(
            UUID("33333333-3333-4333-8333-333333333302"),
            category="Heels",
            name="Nude Heels",
            color="beige",
        )
        history = [
            ConversationHistoryEntry(
                role="assistant",
                content="Here is your look.",
                outfit_generated=True,
                generated_outfit_item_ids=[top_a.id, bottom_a.id, shoes_a.id],
            )
        ]
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=6),
            wardrobe_items=[top_a, top_b, bottom_a, bottom_b, shoes_a, shoes_b],
            conversation_history=history,
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidate = engine.generate_best(
            wardrobe_context=wardrobe,
            occasion="office",
            season="autumn",
            style="classic",
        )
        assert candidate is not None
        assert candidate.item_ids != (top_a.id, bottom_a.id, shoes_a.id)

    def test_engine_generates_multiple_distinct_candidates(self) -> None:
        items = [
            _item(UUID(f"aaaaaaa{a}-aaaa-4aaa-8aaa-aaaaaaaaaaa{a}"), category="Top", name=f"Top {a}")
            for a in range(1, 4)
        ] + [
            _item(UUID(f"bbbbbbb{b}-bbbb-4bbb-8bbb-bbbbbbbbbbb{b}"), category="Trousers", name=f"Pant {b}")
            for b in range(1, 4)
        ] + [
            _item(UUID(f"ccccccc{c}-cccc-4ccc-8ccc-ccccccccccc{c}"), category="Loafers", name=f"Shoe {c}")
            for c in range(1, 3)
        ]
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=len(items)),
            wardrobe_items=items,
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="work",
            season="autumn",
            style="classic",
            limit=8,
        )
        assert len(candidates) >= 4
        signatures = {candidate.item_ids for candidate in candidates}
        assert len(signatures) == len(candidates)

    def test_compute_diversity_adjustment_balances_penalty_and_bonus(self) -> None:
        top = _item(
            UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
            category="Top",
            name="Fresh Top",
            color="red",
        )
        bottom = _item(
            UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
            category="Skirt",
            name="Neutral Skirt",
            color="beige",
        )
        shoes = _item(
            UUID("cccccccc-cccc-4ccc-8ccc-cccccccccc01"),
            category="Heels",
            name="Zebra Heels",
            color="black",
        )
        context = build_diversity_context([], items_by_id={})
        penalty, bonus = compute_diversity_adjustment((top, bottom, shoes), context)
        assert bonus >= 0.0
        assert penalty >= 0.0
