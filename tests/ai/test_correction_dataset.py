from uuid import uuid4

from app.ai.styling.correction_dataset import supervised_record
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.models.category import Category
from app.models.clothing_item import ClothingItem


def _item(**kwargs) -> ClothingItem:
    category = Category(id=uuid4(), name="Top", slug="tops")
    item = ClothingItem(
        id=uuid4(),
        user_id=uuid4(),
        category_id=category.id,
        name="x",
        category=category,
        **kwargs,
    )
    return item


def test_unconfirmed_items_are_not_exportable() -> None:
    item = _item(analysis_status="pending_review", fashion_metadata={"primary_color": "green"})
    assert supervised_record(item) is None


def test_confirmed_record_keeps_raw_and_initial() -> None:
    meta = GarmentFashionMetadata(
        engine_bucket="top",
        primary_color="olive",
        vision_raw={"color": "green"},
        initial_prediction={"primary_color": "green"},
        corrected_fields=["primary_color"],
        user_corrected=True,
        confirmed_at="2026-09-24T00:00:00+00:00",
        analysis_model="qwen3-vl:2b-instruct",
        vision_prompt_version="v3-compact-fashion",
    )
    item = _item(
        analysis_status="confirmed",
        image_path="/uploads/x.jpg",
        fashion_metadata=meta.model_dump(mode="json"),
    )
    record = supervised_record(item)
    assert record is not None
    assert record["vision_raw"]["color"] == "green"
    assert record["initial_prediction"]["primary_color"] == "green"
    assert record["confirmed"]["primary_color"] == "olive"
    assert record["user_corrected"] is True
    assert record["eligible_for_model_eval"] is True
    assert record["eligible_for_supervised_training"] is False


def test_human_manual_is_not_qwen_eval() -> None:
    meta = GarmentFashionMetadata(
        engine_bucket="shoe",
        subcategory="sneaker",
        primary_color="red",
        vision_raw=None,
        initial_prediction=None,
        analysis_model="image_decode_failed",
        label_source="human_manual",
        confirmed_at="2026-09-24T00:00:00+00:00",
    )
    item = _item(
        analysis_status="confirmed",
        image_path="/uploads/x.jpg",
        fashion_metadata=meta.model_dump(mode="json"),
    )
    record = supervised_record(item)
    assert record is not None
    assert record["label_source"] == "human_manual"
    assert record["eligible_for_model_eval"] is False
    assert record["eligible_for_supervised_training"] is False
