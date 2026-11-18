"""Tests for clothing item fashion metadata persistence."""

from uuid import uuid4

import pytest

from app.ai.garment_analysis.analyzer import GarmentAnalyzer
from app.ai.schemas.garment_metadata import GarmentFashionMetadata, ScoredValue
from app.events.projections import ClothingItemProjection, OutfitProjection
from app.events.types import AggregateType
from app.models.category import Category
from app.repositories.category_repository import CategoryRepository
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.event_repository import EventRepository
from app.schemas.clothing_item import ClothingItemCreate, GarmentFashionMetadataUpdate
from app.services.clothing_item_service import ClothingItemService
from app.services.event_store_service import EventStoreService
from app.core.exceptions import InvalidGarmentMetadataError


@pytest.fixture()
def category(db_session) -> Category:
    category = Category(id=uuid4(), name="Dress", slug="dress")
    db_session.add(category)
    db_session.commit()
    return category


@pytest.fixture()
def clothing_item_service(db_session) -> ClothingItemService:
    event_store = EventStoreService(
        EventRepository(db_session),
        clothing_projection=ClothingItemProjection(db_session),
        outfit_projection=OutfitProjection(db_session),
    )
    return ClothingItemService(
        ClothingItemRepository(db_session),
        CategoryRepository(db_session),
        garment_analyzer=GarmentAnalyzer(llm_gateway=None),
        event_store=event_store,
    )


class TestClothingItemMetadata:
    """Metadata save and reanalyze flows."""

    def test_upload_triggers_metadata_analysis(
        self,
        primary_user,
        category,
        clothing_item_service: ClothingItemService,
    ) -> None:
        item = clothing_item_service.create_item(
            primary_user,
            ClothingItemCreate(
                name="Silk Dress",
                category_id=category.id,
                color="black",
                season="summer",
                occasion="party",
            ),
        )
        updated = clothing_item_service.upload_image(
            primary_user,
            item.id,
            filename="dress.png",
            content_type="image/png",
            content=(
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
                b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc``\x00\x00\x00\x04\x00\x01"
                b"\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
            ),
        )
        assert updated.analysis_status == "failed"
        assert updated.fashion_metadata is not None
        assert updated.fashion_metadata.analysis_model != "legacy_fields"

    def test_user_can_save_reviewed_metadata(
        self,
        primary_user,
        category,
        clothing_item_service: ClothingItemService,
    ) -> None:
        item = clothing_item_service.create_item(
            primary_user,
            ClothingItemCreate(name="Blazer", category_id=category.id, color="navy"),
        )
        metadata = GarmentFashionMetadata(
            category="Blazer",
            primary_color="navy",
            style_profiles=[ScoredValue(value="business professional", confidence=0.9)],
            suitable_seasons=["autumn", "winter"],
        )
        updated = clothing_item_service.update_fashion_metadata(
            primary_user,
            item.id,
            GarmentFashionMetadataUpdate(fashion_metadata=metadata),
        )
        assert updated.analysis_status == "confirmed"
        assert updated.fashion_metadata is not None
        assert updated.fashion_metadata.category == "Blazer"
        assert updated.fashion_metadata.display_name
        assert updated.color == "navy"

    def test_confirm_preserves_vision_raw_and_records_corrections(
        self,
        primary_user,
        category,
        clothing_item_service: ClothingItemService,
    ) -> None:
        item = clothing_item_service.create_item(
            primary_user,
            ClothingItemCreate(name="Sweater", category_id=category.id, color="green"),
        )
        predicted = GarmentFashionMetadata(
            engine_bucket="top",
            subcategory="sweater",
            primary_color="green",
            vision_raw={"color": "green", "subtype": "sweater"},
            initial_prediction={"engine_bucket": "top", "subcategory": "sweater", "primary_color": "green"},
            analysis_model="qwen3-vl:2b-instruct",
            vision_prompt_version="v3-compact-fashion",
        )
        clothing_item_service._require_event_store()
        aggregate = clothing_item_service._load_or_bootstrap_aggregate(primary_user.id, item.id)
        aggregate.update({"fashion_metadata": predicted.model_dump(mode="json"), "analysis_status": "pending_review"})
        clothing_item_service._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.CLOTHING_ITEM,
            user_id=primary_user.id,
        )
        corrected = predicted.model_copy(update={"primary_color": "olive"})
        updated = clothing_item_service.update_fashion_metadata(
            primary_user,
            item.id,
            GarmentFashionMetadataUpdate(fashion_metadata=corrected),
        )
        assert updated.analysis_status == "confirmed"
        assert updated.fashion_metadata is not None
        assert updated.fashion_metadata.vision_raw == {"color": "green", "subtype": "sweater"}
        assert updated.fashion_metadata.initial_prediction["primary_color"] == "green"
        assert updated.fashion_metadata.primary_color == "olive"
        assert updated.fashion_metadata.user_corrected is True
        assert updated.fashion_metadata.label_source == "ai_corrected"
        assert "primary_color" in updated.fashion_metadata.corrected_fields
        assert updated.fashion_metadata.correction_diff["primary_color"]["before"] == "green"
        assert updated.fashion_metadata.correction_diff["primary_color"]["after"] == "olive"
        assert updated.fashion_metadata.confirmed_at

    def test_unchanged_confirm_is_not_user_corrected(
        self,
        primary_user,
        category,
        clothing_item_service: ClothingItemService,
    ) -> None:
        item = clothing_item_service.create_item(
            primary_user,
            ClothingItemCreate(name="Sweater", category_id=category.id, color="green"),
        )
        predicted = GarmentFashionMetadata(
            engine_bucket="top",
            subcategory="sweater",
            primary_color="green",
            vision_raw={"color": "green"},
            initial_prediction={"engine_bucket": "top", "subcategory": "sweater", "primary_color": "green"},
        )
        clothing_item_service._require_event_store()
        aggregate = clothing_item_service._load_or_bootstrap_aggregate(primary_user.id, item.id)
        aggregate.update({"fashion_metadata": predicted.model_dump(mode="json"), "analysis_status": "pending_review"})
        clothing_item_service._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.CLOTHING_ITEM,
            user_id=primary_user.id,
        )
        updated = clothing_item_service.update_fashion_metadata(
            primary_user,
            item.id,
            GarmentFashionMetadataUpdate(fashion_metadata=predicted),
        )
        assert updated.fashion_metadata is not None
        assert updated.fashion_metadata.user_corrected is False
        assert updated.fashion_metadata.corrected_fields == []
        assert updated.fashion_metadata.vision_raw == {"color": "green"}
        assert updated.fashion_metadata.label_source == "ai_confirmed"

    def test_rejects_invalid_category_subtype(
        self,
        primary_user,
        category,
        clothing_item_service: ClothingItemService,
    ) -> None:
        item = clothing_item_service.create_item(
            primary_user,
            ClothingItemCreate(name="Item", category_id=category.id, color="gray"),
        )
        with pytest.raises(InvalidGarmentMetadataError):
            clothing_item_service.update_fashion_metadata(
                primary_user,
                item.id,
                GarmentFashionMetadataUpdate(
                    fashion_metadata=GarmentFashionMetadata(
                        engine_bucket="dress",
                        subcategory="skirt",
                        primary_color="gray",
                    )
                ),
            )

    def test_client_cannot_overwrite_vision_raw_or_send_hebrew(
        self,
        primary_user,
        category,
        clothing_item_service: ClothingItemService,
    ) -> None:
        item = clothing_item_service.create_item(
            primary_user,
            ClothingItemCreate(name="Dress", category_id=category.id, color="gray"),
        )
        predicted = GarmentFashionMetadata(
            engine_bucket="bottom",
            subcategory="skirt",
            primary_color="gray",
            material="knit",
            length="mini",
            vision_raw={"subtype": "skirt", "length": "mini"},
            initial_prediction={
                "engine_bucket": "bottom",
                "subcategory": "skirt",
                "primary_color": "gray",
                "material": "knit",
                "length": "mini",
            },
        )
        clothing_item_service._require_event_store()
        aggregate = clothing_item_service._load_or_bootstrap_aggregate(primary_user.id, item.id)
        aggregate.update({"fashion_metadata": predicted.model_dump(mode="json"), "analysis_status": "pending_review"})
        clothing_item_service._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.CLOTHING_ITEM,
            user_id=primary_user.id,
        )
        spoofed = predicted.model_copy(
            update={
                "engine_bucket": "dress",
                "subcategory": "maxi_dress",
                "length": "maxi",
                "sleeve_length": "long",
                "neckline": "turtleneck",
                "vision_raw": {"subtype": "maxi_dress"},
            }
        )
        updated = clothing_item_service.update_fashion_metadata(
            primary_user,
            item.id,
            GarmentFashionMetadataUpdate(fashion_metadata=spoofed),
        )
        assert updated.fashion_metadata is not None
        assert updated.fashion_metadata.vision_raw == {"subtype": "skirt", "length": "mini"}
        assert updated.fashion_metadata.engine_bucket == "dress"
        assert updated.fashion_metadata.subcategory == "maxi_dress"
        assert updated.fashion_metadata.primary_color == "gray"
        assert updated.fashion_metadata.user_corrected is True
        assert updated.fashion_metadata.correction_diff["engine_bucket"]["before"] == "bottom"
        assert updated.fashion_metadata.correction_diff["engine_bucket"]["after"] == "dress"

    def test_reanalyze_uses_legacy_fields_without_image(
        self,
        primary_user,
        category,
        clothing_item_service: ClothingItemService,
    ) -> None:
        item = clothing_item_service.create_item(
            primary_user,
            ClothingItemCreate(
                name="Wool Sweater",
                category_id=category.id,
                color="cream",
                season="winter",
            ),
        )
        updated = clothing_item_service.reanalyze_item(primary_user, item.id)
        assert updated.analysis_status == "pending_review"
        assert updated.fashion_metadata is not None
        assert updated.fashion_metadata.primary_color == "cream"

    def test_manual_confirm_without_vision_is_human_manual(
        self,
        primary_user,
        category,
        clothing_item_service: ClothingItemService,
    ) -> None:
        item = clothing_item_service.create_item(
            primary_user,
            ClothingItemCreate(name="Shoe", category_id=category.id),
        )
        predicted = GarmentFashionMetadata(
            analysis_model="image_decode_failed",
            vision_raw=None,
            initial_prediction=None,
        )
        clothing_item_service._require_event_store()
        aggregate = clothing_item_service._load_or_bootstrap_aggregate(primary_user.id, item.id)
        aggregate.update({"fashion_metadata": predicted.model_dump(mode="json"), "analysis_status": "failed"})
        clothing_item_service._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.CLOTHING_ITEM,
            user_id=primary_user.id,
        )
        updated = clothing_item_service.update_fashion_metadata(
            primary_user,
            item.id,
            GarmentFashionMetadataUpdate(
                fashion_metadata=GarmentFashionMetadata(
                    engine_bucket="shoe",
                    subcategory="sneaker",
                    primary_color="red",
                    analysis_model="image_decode_failed",
                )
            ),
        )
        assert updated.fashion_metadata is not None
        assert updated.fashion_metadata.label_source == "human_manual"
        assert updated.fashion_metadata.user_corrected is False
        assert updated.fashion_metadata.vision_raw is None
