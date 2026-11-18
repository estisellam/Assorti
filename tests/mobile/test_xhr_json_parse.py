"""XHR JSON parse mirrors mobile/src/api/parseXhrJson.ts."""

import json
from pathlib import Path

REAL_IMAGE_UPLOAD_RESPONSE = {
    "id": "11111111-1111-1111-1111-111111111111",
    "name": "פריט חדש",
    "category_id": "22222222-2222-2222-2222-222222222222",
    "category_name": "Bottoms",
    "color": "gray",
    "brand": None,
    "size": None,
    "season": None,
    "occasion": None,
    "image_path": "/uploads/clothing-items/x/y.jpg",
    "notes": None,
    "is_favorite": False,
    "fashion_metadata": {
        "schema_version": "v2",
        "engine_bucket": "bottom",
        "scene_type": "single_garment",
        "field_confidence": {"engine_bucket": 0.7, "subcategory": 0.4, "primary_color": 0.9},
        "perceptual_hash": "abc",
        "display_name": "חצאית סריג אפורה",
        "image_variants": {"thumbnail": "/uploads/t.jpg", "display": "/uploads/d.jpg"},
        "possible_duplicate_item_id": None,
        "category": None,
        "subcategory": "skirt",
        "shoe_type": None,
        "heel_category": None,
        "primary_color": "gray",
        "color_detail": None,
        "secondary_colors": [],
        "accent_colors": [],
        "pattern": "solid",
        "pattern_detail": None,
        "material": "knit",
        "texture": None,
        "fit": None,
        "length": "mini",
        "sleeve_length": None,
        "neckline": None,
        "closure_type": None,
        "heel_height": None,
        "toe_shape": None,
        "bag_type": None,
        "jewelry_type": None,
        "style_profiles": [{"value": "casual", "confidence": 0.6}],
        "suitable_seasons": [],
        "temperature_suitability": [],
        "occasions": [],
        "color_temperature": None,
        "brightness": None,
        "saturation": None,
        "contrast": None,
        "formality_score": 4,
        "statement_piece": False,
        "boldness_score": None,
        "versatility": None,
        "compatibility_hints": [],
        "layering_compatible": True,
        "analyzed_at": "2026-09-24T16:00:00+00:00",
        "analysis_model": "qwen3-vl:2b-instruct",
        "analysis_provider": "ollama",
        "vision_prompt_version": "v3-compact-fashion",
        "vision_raw": {"bucket": "bottom", "subtype": "skirt", "color": "gray"},
        "initial_prediction": {
            "engine_bucket": "bottom",
            "subcategory": "skirt",
            "primary_color": "gray",
            "material": "knit",
            "length": "mini",
        },
        "corrected_fields": [],
        "confirmed_at": None,
        "user_corrected": False,
        "correction_diff": {},
        "prior_confirmed": None,
    },
    "analysis_status": "pending_review",
    "analysis_ran": True,
    "analysis_failed": False,
    "review_needed": True,
    "created_at": "2026-09-24T16:00:00+00:00",
    "updated_at": "2026-09-24T16:00:00+00:00",
}


def parse_xhr_json_body(xhr: dict) -> object:
    status = xhr["status"]
    if status in {204, 205}:
        return None
    response = xhr.get("response")
    if isinstance(response, dict):
        return response
    text = xhr.get("responseText") or ""
    if not str(text).strip():
        if 200 <= status < 300:
            raise ValueError("empty upload response body")
        return None
    return json.loads(text)


def test_parses_real_pending_review_response_text() -> None:
    body = json.dumps(REAL_IMAGE_UPLOAD_RESPONSE)
    parsed = parse_xhr_json_body({"status": 200, "responseText": body, "responseType": ""})
    assert parsed["analysis_status"] == "pending_review"
    assert parsed["fashion_metadata"]["engine_bucket"] == "bottom"
    assert parsed["fashion_metadata"]["initial_prediction"]["subcategory"] == "skirt"
    assert parsed["fashion_metadata"]["vision_raw"]["subtype"] == "skirt"


def test_prefers_response_object_when_response_text_throws() -> None:
    parsed = parse_xhr_json_body(
        {"status": 200, "responseType": "json", "response": REAL_IMAGE_UPLOAD_RESPONSE, "responseText": None}
    )
    assert parsed["id"] == REAL_IMAGE_UPLOAD_RESPONSE["id"]


def test_invalid_json_after_200_is_parse_error_not_transport() -> None:
    try:
        parse_xhr_json_body({"status": 200, "responseText": "{not-json"})
        raise AssertionError("expected parse error")
    except (ValueError, json.JSONDecodeError):
        pass


def test_client_no_longer_maps_success_parse_to_upload_transport() -> None:
    source = Path("mobile/src/api/client.ts").read_text()
    assert "parseXhrJsonBody" in source
    assert "uploadHttpOk: true" in source
    assert "JSON.parse(xhr.responseText)" not in source
