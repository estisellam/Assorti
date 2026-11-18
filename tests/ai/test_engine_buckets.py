"""Tests for unified engine bucket classification."""

import pytest

from app.ai.recommendation.engine_buckets import (
    ACCESSORY_BUCKETS,
    OPTIONAL_BUCKETS,
    bucket_for_slot,
    engine_bucket,
    item_matches_slot,
    slot_for_bucket,
)
from app.ai.recommendation.outfit_validator import category_bucket


class TestEngineBucketClassification:
    """Every garment type maps to a first-class engine bucket."""

    @pytest.mark.parametrize(
        ("category", "name", "expected"),
        [
            ("Tops", "White Blouse", "top"),
            ("Trousers", "Black Pants", "bottom"),
            ("Dresses", "Blue Dress", "dress"),
            ("Loafers", "Beige Loafers", "shoe"),
            ("Slides", "Black Slides", "shoe"),
            ("Shoes", "White Sneakers", "shoe"),
            ("Blazers", "Navy Blazer", "outer"),
            ("Handbags", "Leather Tote", "bag"),
            ("Belts", "Tan Belt", "belt"),
            ("Scarves", "Silk Scarf", "scarf"),
            ("Jewelry", "Gold Necklace", "jewelry"),
            ("Hats", "Wool Beanie", "hat"),
            ("Watches", "Steel Watch", "watch"),
            ("Accessories", "Aviator Sunglasses", "sunglasses"),
            ("Accessories", "White Sneakers", "shoe"),
            ("Skirts", "Wrap Skirt", "bottom"),
            ("Bottoms", "Denim Shorts", "bottom"),
        ],
    )
    def test_engine_bucket_maps_garment_types(self, category: str, name: str, expected: str) -> None:
        assert engine_bucket(category, name) == expected
        assert category_bucket(category, name) == expected

    def test_accessory_buckets_are_subset_of_optional_buckets(self) -> None:
        assert ACCESSORY_BUCKETS.issubset(set(OPTIONAL_BUCKETS))

    def test_slot_mapping_is_consistent(self) -> None:
        assert bucket_for_slot("shoes") == "shoe"
        assert bucket_for_slot("bag") == "bag"
        assert slot_for_bucket("bag") == "bag"
        assert slot_for_bucket("shoe") == "shoes"

    def test_item_matches_slot_uses_bucket_model(self) -> None:
        assert item_matches_slot("Handbags", "Leather Tote", "bag")
        assert item_matches_slot("Belts", "Tan Belt", "belt")
        assert not item_matches_slot("Tops", "White Blouse", "bag")
