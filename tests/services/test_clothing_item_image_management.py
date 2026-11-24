"""Tests for clothing item photo crop and removal (revision 3, item 9)."""

from uuid import uuid4

import pytest

from app.ai.garment_analysis.analyzer import GarmentAnalyzer
from app.core.exceptions import InvalidGarmentMetadataError
from app.events.projections import ClothingItemProjection, OutfitProjection
from app.models.category import Category
from app.repositories.category_repository import CategoryRepository
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.event_repository import EventRepository
from app.schemas.clothing_item import ClothingItemCreate, ImageCrop
from app.services.clothing_item_service import ClothingItemService
from app.services.event_store_service import EventStoreService

_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc``\x00\x00\x00\x04\x00\x01"
    b"\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
)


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


def _create_item_with_image(service: ClothingItemService, user, category_):
    item = service.create_item(
        user,
        ClothingItemCreate(name="Silk Dress", category_id=category_.id, color="black"),
    )
    return service.upload_image(
        user,
        item.id,
        filename="dress.png",
        content_type="image/png",
        content=_PNG_BYTES,
    )


class TestClothingItemImageManagement:
    """Non-destructive crop and photo removal flows."""

    def test_update_image_crop_persists_rectangle(
        self,
        primary_user,
        category,
        clothing_item_service: ClothingItemService,
    ) -> None:
        item = _create_item_with_image(clothing_item_service, primary_user, category)

        updated = clothing_item_service.update_image_crop(
            primary_user,
            item.id,
            ImageCrop(x=0.1, y=0.2, width=0.5, height=0.6, rotation=90),
        )

        assert updated.image_crop is not None
        assert updated.image_crop.rotation == 90
        assert updated.image_crop.width == pytest.approx(0.5)

        cleared = clothing_item_service.update_image_crop(primary_user, item.id, None)
        assert cleared.image_crop is None

    def test_update_image_crop_requires_existing_image(
        self,
        primary_user,
        category,
        clothing_item_service: ClothingItemService,
    ) -> None:
        item = clothing_item_service.create_item(
            primary_user,
            ClothingItemCreate(name="Silk Dress", category_id=category.id),
        )

        with pytest.raises(InvalidGarmentMetadataError):
            clothing_item_service.update_image_crop(
                primary_user,
                item.id,
                ImageCrop(x=0, y=0, width=1, height=1),
            )

    def test_remove_image_clears_photo_and_keeps_item(
        self,
        primary_user,
        category,
        clothing_item_service: ClothingItemService,
    ) -> None:
        item = _create_item_with_image(clothing_item_service, primary_user, category)
        clothing_item_service.update_image_crop(
            primary_user,
            item.id,
            ImageCrop(x=0, y=0, width=1, height=1),
        )

        result = clothing_item_service.remove_image(primary_user, item.id)

        assert result.image_path is None
        assert result.image_crop is None
        refetched = clothing_item_service.get_item(primary_user, item.id)
        assert refetched.id == item.id
        assert refetched.image_path is None
