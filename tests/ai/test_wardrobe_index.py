"""Tests for the outfit engine wardrobe index."""

from unittest.mock import MagicMock
from uuid import UUID

import pytest

from app.ai.cache.wardrobe_version import WardrobeVersionSignature
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.recommendation.user_outfit_constraints import parse_user_outfit_constraints
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.wardrobe_index.cache import WardrobeIndexCache
from app.ai.wardrobe_index.provider import CachedOutfitWardrobeProvider
from app.ai.wardrobe_index.schemas import IndexedGarment, WardrobeIndex
from app.models.category import Category
from app.models.clothing_item import ClothingItem


def _item(uid: str, category: str, name: str, color: str = "navy") -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID(uid),
        name=name,
        category=category,
        color=color,
        tags=[],
    )


def _clothing(uid: str, category_name: str, name: str) -> ClothingItem:
    category = Category(id=UUID(uid), name=category_name, slug=category_name.lower())
    return ClothingItem(
        id=UUID(uid),
        user_id=UUID("99999999-9999-4999-8999-999999999999"),
        name=name,
        category=category,
        category_id=category.id,
        color="black",
        is_favorite=False,
        analysis_status="confirmed",
    )


class TestWardrobeIndex:
    """Wardrobe index groups garments and exposes engine helpers."""

    def test_by_bucket_groups_garments(self) -> None:
        top = _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse")
        shoe = _item("11111111-1111-4111-8111-111111111102", "Shoes", "Nude Loafers")
        index = WardrobeIndex(
            user_id=UUID("99999999-9999-4999-8999-999999999999"),
            version_token="abc123",
            garments=(
                IndexedGarment(item=top, bucket="top"),
                IndexedGarment(item=shoe, bucket="shoe"),
            ),
            total_items=2,
        )
        buckets = index.by_bucket()
        assert len(buckets["top"]) == 1
        assert len(buckets["shoe"]) == 1
        assert index.bucket_counts() == {"top": 1, "shoe": 1}


class TestCachedOutfitWardrobeProvider:
    """Provider loads the complete wardrobe and caches by version token."""

    def test_provider_builds_and_caches_index(self, primary_user) -> None:
        user_id = primary_user.id
        repository = MagicMock()
        repository.list_all_by_user.return_value = [
            _clothing("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse"),
            _clothing("11111111-1111-4111-8111-111111111102", "Shoes", "Nude Loafers"),
        ]
        version_service = MagicMock()
        version_service.compute_signature.return_value = WardrobeVersionSignature(
            token="version-1",
            item_count=2,
            outfit_count=0,
        )
        cache = WardrobeIndexCache()
        provider = CachedOutfitWardrobeProvider(
            clothing_item_repository=repository,
            wardrobe_version_service=version_service,
            wardrobe_index_cache=cache,
        )

        first = provider.get_index(user_id)
        second = provider.get_index(user_id)

        assert first is second
        assert first.total_items == 2
        assert len(first.all_items()) == 2
        repository.list_all_by_user.assert_called_once_with(user_id)

    def test_provider_rebuilds_when_version_changes(self, primary_user) -> None:
        user_id = primary_user.id
        repository = MagicMock()
        repository.list_all_by_user.return_value = [
            _clothing("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse"),
        ]
        version_service = MagicMock()
        version_service.compute_signature.side_effect = [
            WardrobeVersionSignature(token="version-1", item_count=1, outfit_count=0),
            WardrobeVersionSignature(token="version-2", item_count=1, outfit_count=0),
        ]
        provider = CachedOutfitWardrobeProvider(
            clothing_item_repository=repository,
            wardrobe_version_service=version_service,
            wardrobe_index_cache=WardrobeIndexCache(),
        )

        first = provider.get_index(user_id)
        second = provider.get_index(user_id)

        assert first.version_token == "version-1"
        assert second.version_token == "version-2"
        assert repository.list_all_by_user.call_count == 2


class TestEngineUsesWardrobeIndex:
    """Outfit engine searches the complete index instead of filtered LLM context."""

    def test_complete_outfit_succeeds_with_index_even_when_context_omits_shoes(self) -> None:
        message = "Help me build a complete outfit from my wardrobe today."
        constraints = parse_user_outfit_constraints(message, wardrobe_items=[])
        filtered_context = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=4),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                _item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
            ],
        )
        wardrobe_index = WardrobeIndex(
            user_id=UUID("99999999-9999-4999-8999-999999999999"),
            version_token="test",
            garments=(
                IndexedGarment(
                    item=_item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                    bucket="top",
                ),
                IndexedGarment(
                    item=_item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
                    bucket="bottom",
                ),
                IndexedGarment(
                    item=_item("11111111-1111-4111-8111-111111111103", "Shoes", "Nude Loafers", "nude"),
                    bucket="shoe",
                ),
            ),
            total_items=3,
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=filtered_context,
            occasion=None,
            season=None,
            style=None,
            user_constraints=constraints,
            wardrobe_index=wardrobe_index,
            limit=3,
        )
        assert candidates
        assert engine.last_diagnostics is not None
        assert engine.last_diagnostics.engine_item_count == 3

    def test_engine_falls_back_to_context_items_without_index(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=2),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse"),
                _item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants"),
            ],
        )
        engine = RuleBasedOutfitCandidateEngine()
        engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion=None,
            season=None,
            style=None,
            limit=1,
        )
        assert engine.last_diagnostics is not None
        assert engine.last_diagnostics.engine_item_count == 2
