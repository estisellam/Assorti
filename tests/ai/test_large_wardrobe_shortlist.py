"""Deterministic engine scale: Fashion Brain always gets a bounded shortlist."""

from uuid import UUID

from app.ai.recommendation.candidate_retrieval import MAX_OUTFIT_CANDIDATES, pool_from_outfits
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)


def _wardrobe(size: int) -> list[WardrobeItemContext]:
    items: list[WardrobeItemContext] = []
    buckets = [
        ("Top", "top"),
        ("Trousers", "bottom"),
        ("Skirt", "bottom"),
        ("Dress", "dress"),
        ("Shoes", "shoe"),
        ("Bag", "bag"),
    ]
    colors = ["black", "navy", "ivory", "burgundy", "beige", "white"]
    for index in range(size):
        category, bucket = buckets[index % len(buckets)]
        color = colors[index % len(colors)]
        items.append(
            WardrobeItemContext(
                id=UUID(int=index + 1),
                name=f"{color} {category} {index}",
                category=category,
                color=color,
                fashion_metadata=GarmentFashionMetadata(
                    engine_bucket=bucket,
                    primary_color=color,
                    heel_category="flat" if bucket == "shoe" else None,
                ),
            )
        )
    return items


def _run(size: int) -> tuple[int, int]:
    items = _wardrobe(size)
    wardrobe = WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=size),
        wardrobe_items=items,
    )
    engine = RuleBasedOutfitCandidateEngine()
    candidates = engine.generate_candidates(
        wardrobe_context=wardrobe,
        occasion="casual",
        season=None,
        style=None,
        limit=MAX_OUTFIT_CANDIDATES,
    )
    pool = pool_from_outfits(candidates, {item.id: item for item in items})
    return len(candidates), len(pool.outfits)


def test_large_wardrobe_shortlist_is_bounded() -> None:
    for size in (50, 100, 250, 500):
        generated, shortlisted = _run(size)
        assert generated <= MAX_OUTFIT_CANDIDATES
        assert shortlisted <= MAX_OUTFIT_CANDIDATES
        assert shortlisted >= 1
