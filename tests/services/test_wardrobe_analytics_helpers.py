"""Tests for wardrobe dashboard analytics helpers."""

from app.queries.wardrobe_dashboard_analytics import (
    completeness_rows,
    season_distribution,
    wardrobe_distribution,
)
from app.repositories.clothing_item_repository import SeasonCountRecord


class TestWardrobeAnalyticsHelpers:
    def test_wardrobe_distribution_groups_engine_buckets(self) -> None:
        rows = wardrobe_distribution(
            {
                "top": 4,
                "bottom": 2,
                "shoe": 1,
                "bag": 2,
                "scarf": 1,
            }
        )
        labels = {row.label: row.value for row in rows}
        assert labels["Tops"] == 4
        assert labels["Accessories"] == 3

    def test_season_distribution_normalizes_autumn_and_all_season(self) -> None:
        rows = season_distribution(
            [
                SeasonCountRecord(season="fall", count=2),
                SeasonCountRecord(season="all season", count=1),
            ]
        )
        labels = {row.label: row.value for row in rows}
        assert labels["Autumn"] == 2
        assert labels["All Season"] == 1

    def test_completeness_rows_cap_at_one_hundred(self) -> None:
        rows = completeness_rows({"top": 20, "bottom": 10, "shoe": 8})
        tops = next(row for row in rows if row.label == "Tops")
        assert tops.percentage == 100
