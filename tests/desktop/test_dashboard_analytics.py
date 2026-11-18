"""Tests for wardrobe analytics chart data."""

from modules.analytics.analytics import build_wardrobe_analytics_snapshot


def test_build_wardrobe_analytics_snapshot_from_payloads() -> None:
    snapshot = build_wardrobe_analytics_snapshot(
        clothing_items=[
            {
                "category_id": "cat-1",
                "color": "black",
                "season": "winter",
                "is_favorite": True,
                "created_at": "2026-01-15T10:00:00+00:00",
            },
            {
                "category_id": "cat-2",
                "color": "beige",
                "season": "summer",
                "is_favorite": False,
                "created_at": "2026-02-10T10:00:00+00:00",
            },
        ],
        outfits=[
            {"created_at": "2026-02-12T10:00:00+00:00", "generated_by": "adele"},
        ],
        analytics_payload={
            "wardrobe_distribution": [
                {"label": "Tops", "value": 3},
                {"label": "Shoes", "value": 1},
            ],
            "insight_cards": [
                {
                    "title": "Neutral palette",
                    "observation": "You own mostly neutral colors.",
                }
            ],
            "completeness": [
                {"label": "Tops", "percentage": 92},
                {"label": "Shoes", "percentage": 65},
            ],
            "outfit_summary": {"saved": 2, "favorite": 1, "generated": 1},
        },
    )

    assert snapshot.wardrobe_distribution[0].label == "Tops"
    assert snapshot.favorite_distribution[0].value == 1
    assert snapshot.outfit_history[0].label == "Generated"
    assert snapshot.insight_cards[0].title == "Neutral palette"
    assert snapshot.completeness[0].percentage == 92


def test_empty_wardrobe_snapshot() -> None:
    snapshot = build_wardrobe_analytics_snapshot(
        clothing_items=[],
        outfits=[],
        analytics_payload=None,
    )
    assert snapshot.is_empty is True
