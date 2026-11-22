import json
from types import SimpleNamespace
from uuid import uuid4

from app.ai.garment_analysis.analyzer import GarmentAnalyzer
from app.ai.recommendation.metadata_resolver import resolve_garment_metadata
from app.ai.schemas.wardrobe_context import WardrobeItemContext


class _VisionGateway:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def complete(self, request) -> str:  # noqa: ANN001
        return json.dumps(self.payload)

    def complete_with_image(self, request, *, image_base64: str, model: str | None = None) -> str:  # noqa: ANN001
        return json.dumps(self.payload)


def test_vision_success_normalizes_slip_dress() -> None:
    analyzer = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {
                "scene_type": "single_garment",
                "engine_bucket": "dress",
                "subcategory": "slip_dress",
                "primary_color": "BLACK",
                "material": "satin",
                "length": "midi",
                "formality_score": 7,
                "field_confidence": {"engine_bucket": 0.92, "primary_color": 0.88, "material": 0.7},
            }
        ),
        vision_model="mock-vision",
    )
    meta = analyzer.analyze_image_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 20)
    assert meta.scene_type == "single_garment"
    assert meta.engine_bucket == "dress"
    assert meta.subcategory == "slip_dress"
    assert meta.primary_color == "black"
    assert meta.material == "satin"
    assert meta.length == "midi"
    assert meta.formality_score == 7
    assert meta.field_confidence["engine_bucket"] == 0.92
    assert meta.field_confidence["material"] <= 0.55


def test_unknown_enum_and_prose_become_null() -> None:
    analyzer = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {
                "scene_type": "not-a-scene",
                "engine_bucket": "probably a chic shirt",
                "primary_color": "chartreuse-ish",
                "material": "mystery fabric",
                "neckline": "whatever",
            }
        ),
        vision_model="mock-vision",
    )
    meta = analyzer.analyze_image_bytes(b"x" * 30)
    assert meta.engine_bucket is None
    assert meta.primary_color is None
    assert meta.material is None
    assert meta.neckline is None
    assert meta.scene_type == "uncertain"


def test_malformed_json_does_not_pretend_legacy_was_vision() -> None:
    class Broken:
        def complete(self, request) -> str:  # noqa: ANN001
            return "not-json"

        def complete_with_image(self, request, *, image_base64: str, model: str | None = None) -> str:  # noqa: ANN001
            raise TimeoutError("vision timeout")

    analyzer = GarmentAnalyzer(llm_gateway=Broken(), vision_model="mock-vision")
    item = SimpleNamespace(
        id=uuid4(),
        tags=[],
        season=None,
        occasion=None,
        color="navy",
        category=SimpleNamespace(name="Top"),
    )
    try:
        analyzer.analyze_item(item, image_bytes=b"abc")
        raise AssertionError("expected vision error")
    except TimeoutError:
        pass


def test_vision_disabled_uses_legacy_when_no_image() -> None:
    analyzer = GarmentAnalyzer(llm_gateway=object(), vision_model="")
    item = SimpleNamespace(
        id=uuid4(),
        tags=[],
        season=None,
        occasion=None,
        color="black",
        category=SimpleNamespace(name="Dress"),
    )
    meta = analyzer.analyze_item(item)
    assert meta.analysis_model == "legacy_fields"


def test_multi_garment_scene_not_forced_to_single() -> None:
    analyzer = GarmentAnalyzer(
        llm_gateway=_VisionGateway({"scene_type": "multiple_garments", "engine_bucket": "dress"}),
        vision_model="mock-vision",
    )
    meta = analyzer.analyze_image_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 20)
    assert meta.scene_type == "multiple_garments"


def test_worn_outfit_scene() -> None:
    analyzer = GarmentAnalyzer(
        llm_gateway=_VisionGateway({"scene_type": "worn_outfit", "engine_bucket": "top"}),
        vision_model="mock-vision",
    )
    meta = analyzer.analyze_image_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 20)
    assert meta.scene_type == "worn_outfit"


def test_confirmed_metadata_reaches_resolver() -> None:
    item = WardrobeItemContext(
        id=uuid4(),
        name="Ignore me",
        category="Accessories",
        color="red",
        fashion_metadata=None,
    )
    item.fashion_metadata = analyzer_meta = GarmentFashionMetadata_from_confirm()
    resolved = resolve_garment_metadata(item)
    assert resolved.engine_bucket == "dress"
    assert resolved.primary_color == "black"
    assert resolved.material == "satin"
    assert analyzer_meta.display_name


def GarmentFashionMetadata_from_confirm():
    from app.ai.schemas.garment_metadata import GarmentFashionMetadata
    from app.ai.styling.garment_vocab import display_name_he

    meta = GarmentFashionMetadata(
        engine_bucket="dress",
        subcategory="slip_dress",
        primary_color="black",
        material="satin",
        length="midi",
        scene_type="single_garment",
    )
    return meta.model_copy(
        update={
            "display_name": display_name_he(
                engine_bucket=meta.engine_bucket,
                subtype=meta.subcategory,
                color=meta.primary_color,
                material=meta.material,
                length=meta.length,
            )
        }
    )


def test_markdown_fenced_json_is_parsed() -> None:
    fenced = """```json
{"scene_type": "single_garment", "engine_bucket": "top", "primary_color": "navy blue"}
```"""

    class FenceGateway:
        def complete(self, request) -> str:  # noqa: ANN001
            return fenced

        def complete_with_image(self, request, *, image_base64: str, model: str | None = None) -> str:  # noqa: ANN001
            return fenced

    analyzer = GarmentAnalyzer(llm_gateway=FenceGateway(), vision_model="mock-vision")
    meta = analyzer.analyze_image_bytes(b"png-bytes")
    assert meta.engine_bucket == "top"
    assert meta.primary_color == "navy"
    assert meta.scene_type == "single_garment"
    assert meta.field_confidence.get("material") is None or meta.field_confidence["material"] <= 0.55


def test_prose_wrapped_json_is_parsed() -> None:
    wrapped = 'Here you go:\n{"scene_type":"single_garment","engine_bucket":"shoe","heel_category":"stiletto","field_confidence":{"heel_category":0.2}}\nThanks.'
    class Wrap:
        def complete(self, request) -> str:  # noqa: ANN001
            return wrapped

        def complete_with_image(self, request, *, image_base64: str, model: str | None = None) -> str:  # noqa: ANN001
            return wrapped

    meta = GarmentAnalyzer(llm_gateway=Wrap(), vision_model="mock-vision").analyze_image_bytes(b"x")
    assert meta.engine_bucket == "shoe"
    assert meta.heel_category is None


def test_compact_vision_keys_are_normalized() -> None:
    analyzer = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {
                "scene": "single_garment",
                "bucket": "shoe",
                "subtype": "mule",
                "color": "black",
                "pattern": "animal",
                "shoe": "mule",
                "heel": "stiletto",
                "conf": {"bucket": 0.9, "color": 0.8, "heel": 0.9},
            }
        ),
        vision_model="mock-vision",
    )
    meta = analyzer.analyze_image_bytes(b"x")
    assert meta.scene_type == "single_garment"
    assert meta.engine_bucket == "shoe"
    assert meta.shoe_type == "mule"
    assert meta.heel_category == "stiletto"
    assert meta.primary_color == "black"
    assert meta.pattern == "animal"
    assert meta.vision_raw["bucket"] == "shoe"
    assert meta.field_confidence["engine_bucket"] == 0.9
    assert meta.field_confidence["heel_category"] == 0.9
    analyzer = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {
                "engine_bucket": "shoe",
                "scene_type": "single_garment",
                "heel_category": "stiletto",
                "field_confidence": {"heel_category": 0.3},
            }
        ),
        vision_model="mock-vision",
    )
    meta = analyzer.analyze_image_bytes(b"x")
    assert meta.engine_bucket == "shoe"
    assert meta.heel_category is None


def test_placeholder_subtype_is_dropped() -> None:
    meta = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {"bucket": "top", "subtype": "specific garment type", "color": "green"}
        ),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert meta.subcategory is None
    assert meta.engine_bucket == "top"
    assert meta.primary_color == "green"


def test_subtype_slingback_wins_over_shoe_mule() -> None:
    meta = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {"subtype": "slingback", "shoe": "mule", "bucket": 0, "heel": "flat"}
        ),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert meta.engine_bucket == "shoe"
    assert meta.shoe_type == "slingback"
    assert meta.subcategory == "slingback"
    assert meta.heel_category == "flat"


def test_mule_infers_shoe_bucket() -> None:
    meta = GarmentAnalyzer(
        llm_gateway=_VisionGateway({"subtype": "mule", "shoe": "mule", "heel": "stiletto"}),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert meta.engine_bucket == "shoe"
    assert meta.shoe_type == "mule"
    assert meta.heel_category == "stiletto"


def test_invalid_subtype_is_dropped() -> None:
    meta = GarmentAnalyzer(
        llm_gateway=_VisionGateway({"bucket": "top", "subtype": "hoodie-but-not-in-vocab"}),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert meta.subcategory is None
    assert meta.engine_bucket == "top"


def test_material_and_footwear_normalization() -> None:
    meta = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {
                "bucket": "shoe",
                "subtype": "slingback",
                "shoe": "slingback",
                "heel": "flat",
                "material": "crochet",
                "color": "beige",
            }
        ),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert meta.shoe_type == "slingback"
    assert meta.heel_category == "flat"
    assert meta.material == "crochet"
    # No confidence was reported for material here (Phase 3.5x): the parser must
    # not fabricate one, rather than showing the user a misleading fixed number.
    assert meta.field_confidence.get("material") is None


def test_cardigan_maps_to_outer() -> None:
    meta = GarmentAnalyzer(
        llm_gateway=_VisionGateway({"bucket": "top", "subtype": "cardigan", "sleeve": "long"}),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert meta.engine_bucket == "outer"
    assert meta.subcategory == "cardigan"
    assert meta.sleeve_length == "long"


def test_color_and_pattern_details() -> None:
    meta = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {"bucket": "dress", "subtype": "slip_dress", "color": "mint", "pattern": "leopard"}
        ),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert meta.primary_color == "green"
    assert meta.color_detail == "mint"
    assert meta.pattern == "animal"
    assert meta.pattern_detail == "leopard"


def test_missing_and_malformed_confidence_are_conservative() -> None:
    missing = GarmentAnalyzer(
        llm_gateway=_VisionGateway({"bucket": "top", "subtype": "sweater"}),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert missing.field_confidence == {}
    assert missing.engine_bucket == "top"
    malformed = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {"bucket": "top", "conf": {"bucket": "sure", "color": None, "heel": "0.9"}}
        ),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert "engine_bucket" not in malformed.field_confidence
    assert malformed.field_confidence.get("heel_category") == 0.9


def test_null_uncertain_fields_stay_none() -> None:
    meta = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {
                "bucket": "bag",
                "subtype": "crescent",
                "color": "burgundy",
                "material": None,
                "pattern": None,
                "sleeve": None,
            }
        ),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert meta.engine_bucket == "bag"
    assert meta.bag_type == "crescent"
    assert meta.primary_color == "burgundy"
    assert meta.material is None
    assert meta.pattern is None
    assert meta.sleeve_length is None


def test_pattern_detail_only_when_animal() -> None:
    meta = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {"bucket": "top", "pattern": "stripe", "pattern_detail": "zebra", "color": "black, white"}
        ),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert meta.pattern == "stripe"
    assert meta.pattern_detail is None
    assert meta.primary_color == "black"


def test_v2_records_remain_readable() -> None:
    from app.ai.schemas.garment_metadata import GarmentFashionMetadata

    legacy = GarmentFashionMetadata(
        schema_version="v2",
        engine_bucket="top",
        vision_prompt_version="v2-compact-visual",
        vision_raw={"bucket": "top", "subtype": "specific garment type"},
    )
    assert legacy.color_detail is None
    assert legacy.pattern_detail is None
    assert legacy.vision_prompt_version == "v2-compact-visual"


def test_bucket_incompatible_fields_are_dropped() -> None:
    mule = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {"bucket": "shoe", "subtype": "mule", "length": "mini", "sleeve": "long", "fit": "slim"}
        ),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert mule.engine_bucket == "shoe"
    assert mule.shoe_type == "mule"
    assert mule.length is None
    assert mule.sleeve_length is None
    assert mule.fit is None
    sweater = GarmentAnalyzer(
        llm_gateway=_VisionGateway({"bucket": "top", "subtype": "sweater", "length": "midi"}),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert sweater.length is None
    bag = GarmentAnalyzer(
        llm_gateway=_VisionGateway(
            {"bucket": "bag", "subtype": "crescent", "sleeve": "sleeveless", "neckline": "crew", "Cues": "slingback"}
        ),
        vision_model="mock-vision",
    ).analyze_image_bytes(b"x")
    assert bag.bag_type == "crescent"
    assert bag.sleeve_length is None
    assert bag.neckline is None
    assert bag.vision_raw is not None
    assert bag.vision_raw.get("Cues") == "slingback"
    assert bag.initial_prediction is not None
    assert bag.initial_prediction["bag_type"] == "crescent"
