"""Tests for LLM response payload normalization."""

import json

import pytest

from app.ai.schemas.intent import AdelleIntent
from app.ai.services.response_normalizer import normalize_response_payload
from app.ai.services.response_validator import ResponseValidator, ValidationContext
from app.core.exceptions import InvalidAIResponseError
from uuid import UUID

KNOWN_ITEM_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")


def _context() -> ValidationContext:
    return ValidationContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        allowed_item_ids=frozenset({KNOWN_ITEM_ID}),
        allowed_outfit_ids=frozenset(),
    )


class TestNormalizeResponsePayload:
    """Harmless null and missing fields are repaired before validation."""

    def test_missing_categories_null_becomes_empty_list(self) -> None:
        payload = {
            "assistant_message": "I'd pair your navy blazer with ivory trousers.",
            "recommended_item_ids": [str(KNOWN_ITEM_ID)],
            "missing_categories": None,
        }
        normalized, repairs = normalize_response_payload(payload)
        assert normalized["missing_categories"] == []
        assert any("missing_categories" in repair for repair in repairs)

    def test_recommended_item_ids_null_becomes_empty_list(self) -> None:
        payload = {
            "assistant_message": "What are we dressing for?",
            "recommended_item_ids": None,
        }
        normalized, _repairs = normalize_response_payload(payload)
        assert normalized["recommended_item_ids"] == []

    def test_missing_list_fields_default_to_empty(self) -> None:
        payload = {"assistant_message": "Short reply."}
        normalized, repairs = normalize_response_payload(payload)
        assert normalized["item_recommendations"] == []
        assert normalized["outfit_recommendations"] == []
        assert normalized["explanations"] == []
        assert repairs

    def test_null_confidence_defaults_to_zero(self) -> None:
        payload = {
            "assistant_message": "Short reply.",
            "confidence": None,
        }
        normalized, repairs = normalize_response_payload(payload)
        assert normalized["confidence"] == 0.0
        assert "defaulted_null_confidence" in repairs

    def test_validator_accepts_missing_categories_null_payload(self) -> None:
        """Exact failure case: missing_categories null must not cause HTTP 502."""
        payload = {
            "assistant_message": "I'd pair your navy tee with beige chinos. Très chic.",
            "recommended_item_ids": [str(KNOWN_ITEM_ID)],
            "recommended_outfit_ids": None,
            "missing_categories": None,
            "item_recommendations": None,
            "confidence": 0.9,
        }
        validator = ResponseValidator()
        result = validator.validate_and_repair(json.dumps(payload), _context())
        assert result.output.missing_categories == []
        assert result.output.recommended_item_ids == [KNOWN_ITEM_ID]

    def test_json_in_markdown_fence_is_extracted(self) -> None:
        payload = {
            "assistant_message": "I'd keep it simple.",
            "recommended_item_ids": [],
            "missing_categories": [],
            "confidence": 0.8,
        }
        raw = f"Here you go:\n```json\n{json.dumps(payload)}\n```"
        validator = ResponseValidator()
        result = validator.validate_and_repair(raw, _context())
        assert result.output.assistant_message == "I'd keep it simple."

    def test_text_before_json_is_extracted(self) -> None:
        payload = {
            "assistant_message": "I love this combination.",
            "recommended_item_ids": [],
            "missing_categories": [],
            "confidence": 0.7,
        }
        raw = f"Sure — {json.dumps(payload)}"
        validator = ResponseValidator()
        result = validator.validate_and_repair(raw, _context())
        assert "love this combination" in result.output.assistant_message

    def test_missing_assistant_message_gets_hebrew_fallback(self) -> None:
        payload = {
            "recommended_item_ids": [],
            "confidence": 0.5,
        }
        normalized, repairs = normalize_response_payload(payload)
        assert normalized["assistant_message"]
        assert "defaulted_missing_assistant_message" in repairs
        validator = ResponseValidator()
        result = validator.validate_and_repair(json.dumps(payload), _context())
        assert result.output.assistant_message

    def test_caption_alias_fills_assistant_message(self) -> None:
        payload = {
            "caption": "A soft flowing dress for the ceremony.",
            "recommended_item_ids": [],
        }
        normalized, repairs = normalize_response_payload(payload)
        assert normalized["assistant_message"] == "A soft flowing dress for the ceremony."
        assert any("assistant_message" in repair for repair in repairs)

    def test_malformed_json_raises(self) -> None:
        validator = ResponseValidator()
        with pytest.raises(InvalidAIResponseError):
            validator.validate_and_repair("not json at all", _context())

    def test_serialized_payload_never_has_null_collections(self) -> None:
        payload = {
            "assistant_message": "What are we dressing for?",
            "missing_categories": None,
            "recommended_item_ids": None,
        }
        validator = ResponseValidator()
        result = validator.validate_and_repair(json.dumps(payload), _context())
        dumped = result.output.model_dump(mode="json")
        for key in (
            "recommended_item_ids",
            "recommended_outfit_ids",
            "missing_categories",
            "item_recommendations",
            "outfit_recommendations",
            "shopping_recommendations",
            "explanations",
        ):
            assert dumped[key] is not None
            assert isinstance(dumped[key], list)

    def test_explanation_entry_without_text_is_repaired(self) -> None:
        payload = {
            "assistant_message": "Try your navy tee with beige chinos.",
            "recommended_item_ids": [str(KNOWN_ITEM_ID)],
            "explanations": [{"item_id": str(KNOWN_ITEM_ID)}],
            "confidence": 0.9,
        }
        normalized, repairs = normalize_response_payload(payload)
        assert normalized["explanations"][0]["explanation"] == ""
        validator = ResponseValidator()
        result = validator.validate_and_repair(json.dumps(normalized), _context())
        assert result.output.explanations[0].item_id == KNOWN_ITEM_ID
        assert result.output.explanations[0].explanation

    def test_explanation_reasoning_alias_is_mapped(self) -> None:
        payload = {
            "assistant_message": "Try your navy tee.",
            "recommended_item_ids": [str(KNOWN_ITEM_ID)],
            "explanations": [
                {
                    "item_id": str(KNOWN_ITEM_ID),
                    "reasoning": "Navy is versatile for casual summer looks.",
                }
            ],
            "confidence": 0.9,
        }
        normalized, _repairs = normalize_response_payload(payload)
        assert (
            normalized["explanations"][0]["explanation"]
            == "Navy is versatile for casual summer looks."
        )

    def test_partial_item_recommendation_is_normalized(self) -> None:
        payload = {
            "assistant_message": "Wear your navy tee.",
            "recommended_item_ids": [str(KNOWN_ITEM_ID)],
            "item_recommendations": [{"item_id": str(KNOWN_ITEM_ID)}],
            "confidence": 0.85,
        }
        normalized, _repairs = normalize_response_payload(payload)
        entry = normalized["item_recommendations"][0]
        assert entry["recommendation_score"] == 0.5
        assert entry["confidence"] == 0.7
        assert entry["recommendation_priority"] == "medium"
        validator = ResponseValidator()
        result = validator.validate_and_repair(json.dumps(normalized), _context())
        assert result.output.item_recommendations[0].item_id == KNOWN_ITEM_ID
        assert result.output.item_recommendations[0].explanation
