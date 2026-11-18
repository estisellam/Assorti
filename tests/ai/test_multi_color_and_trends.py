from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_item
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.styling.garment_vocab import canonicalize_edit_tokens
from app.ai.styling.trend_signal import TrendSignal


def _item(*, color: str, secondary: list[str], distribution: dict[str, int] | None = None) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=uuid4(),
        name="Sneaker",
        category="Shoes",
        color=color,
        brand=None,
        season=None,
        occasion=None,
        image_path=None,
        is_favorite=False,
        tags=[],
        fashion_metadata=GarmentFashionMetadata(
            primary_color=color,
            secondary_colors=secondary,
            color_distribution=distribution or {},
            engine_bucket="shoe",
            subcategory="sneaker",
        ),
    )


def test_secondary_color_preference_is_weaker_than_primary() -> None:
    liked_red = OutfitScoringContext(color_preference_delta={"red": 0.36})
    mostly_red = _item(color="red", secondary=["pink"], distribution={"red": 70, "pink": 30})
    mostly_pink = _item(color="pink", secondary=["red"], distribution={"pink": 70, "red": 30})
    assert score_item(mostly_red, liked_red) > score_item(mostly_pink, liked_red)


def test_excluded_secondary_color_penalizes_item() -> None:
    context = OutfitScoringContext(excluded_colors=("pink",))
    striped = _item(color="red", secondary=["pink"])
    pure = _item(color="red", secondary=[])
    assert score_item(striped, context) < score_item(pure, context)


def test_canonicalize_secondary_colors_and_distribution() -> None:
    out = canonicalize_edit_tokens(
        {
            "primary_color": "red",
            "secondary_colors": ["pink", "white", "red"],
            "color_distribution": {"red": 70, "pink": 20, "white": 10},
        }
    )
    assert out["primary_color"] == "red"
    assert out["secondary_colors"] == ["pink", "white"]
    assert out["color_distribution"]["red"] == 70


def test_stale_trend_is_not_fresh() -> None:
    old = TrendSignal(
        trend_name="burgundy moment",
        last_seen=datetime.now(timezone.utc) - timedelta(days=400),
        confidence=0.8,
        source_count=2,
    )
    fresh = TrendSignal(
        trend_name="burgundy moment",
        last_seen=datetime.now(timezone.utc) - timedelta(days=10),
        confidence=0.8,
        source_count=2,
    )
    assert old.is_fresh() is False
    assert fresh.is_fresh() is True
