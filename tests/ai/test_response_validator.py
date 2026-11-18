"""Unit tests for ResponseValidator."""

import json
from uuid import UUID

import pytest

from app.ai.schemas.intent import AdelleIntent
from app.ai.services.response_validator import ResponseValidator, ValidationContext
from app.core.exceptions import AIResponseValidationError, InvalidAIResponseError

KNOWN_ITEM_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
KNOWN_OUTFIT_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
UNKNOWN_ITEM_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")


def _validation_context() -> ValidationContext:
    return ValidationContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        allowed_item_ids=frozenset({KNOWN_ITEM_ID}),
        allowed_outfit_ids=frozenset({KNOWN_OUTFIT_ID}),
    )


def _style_context(user_message: str) -> ValidationContext:
    return ValidationContext(
        intent=AdelleIntent.STYLE_QUESTION,
        allowed_item_ids=frozenset(),
        allowed_outfit_ids=frozenset(),
        user_message=user_message,
    )


def test_response_validator_accepts_valid_json() -> None:
    """Valid structured responses pass validation unchanged."""
    payload = {
        "assistant_message": "Try your navy tee with beige chinos.",
        "recommended_item_ids": [str(KNOWN_ITEM_ID)],
        "recommended_outfit_ids": [],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [
            {
                "item_id": str(KNOWN_ITEM_ID),
                "outfit_id": None,
                "explanation": "Navy is versatile for casual summer looks.",
            }
        ],
        "confidence": 0.88,
    }
    validator = ResponseValidator()

    result = validator.validate_and_repair(json.dumps(payload), _validation_context())

    assert result.output.recommended_item_ids == [KNOWN_ITEM_ID]
    assert result.output.confidence == 0.88
    assert len(result.output.item_recommendations) == 1
    assert result.output.item_recommendations[0].item_id == KNOWN_ITEM_ID


def test_response_validator_parses_json_code_block() -> None:
    """JSON wrapped in markdown code fences is parsed successfully."""
    payload = {
        "assistant_message": "Minimal styling works well here.",
        "recommended_item_ids": [],
        "recommended_outfit_ids": [],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [],
        "confidence": 0.7,
    }
    raw = f"```json\n{json.dumps(payload)}\n```"
    validator = ResponseValidator()

    result = validator.validate_and_repair(raw, _validation_context())

    assert result.output.assistant_message == "Minimal styling works well here."


def test_response_validator_removes_hallucinated_item_ids() -> None:
    """Unknown wardrobe item IDs are stripped from the final payload."""
    payload = {
        "assistant_message": "Here is a look.",
        "recommended_item_ids": [str(KNOWN_ITEM_ID), str(UNKNOWN_ITEM_ID)],
        "recommended_outfit_ids": [],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [],
        "confidence": 1.2,
    }
    validator = ResponseValidator()

    result = validator.validate_and_repair(json.dumps(payload), _validation_context())

    assert result.repaired is True
    assert result.output.recommended_item_ids == [KNOWN_ITEM_ID]
    assert UNKNOWN_ITEM_ID in result.removed_item_ids
    assert result.output.confidence == 1.0


def test_response_validator_deduplicates_ids() -> None:
    """Duplicate recommended IDs are removed while preserving order."""
    payload = {
        "assistant_message": "Repeat suggestion.",
        "recommended_item_ids": [str(KNOWN_ITEM_ID), str(KNOWN_ITEM_ID)],
        "recommended_outfit_ids": [],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [],
        "confidence": 0.5,
    }
    validator = ResponseValidator()

    result = validator.validate_and_repair(json.dumps(payload), _validation_context())

    assert result.repaired is True
    assert result.output.recommended_item_ids == [KNOWN_ITEM_ID]


def test_response_validator_strips_hallucinated_item_ids() -> None:
    """Invalid recommended_item_ids are removed before schema validation."""
    payload = {
        "assistant_message": "Consider adding neutral chinos.",
        "recommended_item_ids": ["BCHN-12345", str(KNOWN_ITEM_ID)],
        "recommended_outfit_ids": ["not-a-uuid"],
        "shopping_recommendations": [
            {
                "suggestion": "Beige chinos",
                "reasoning": "They balance your navy tops.",
            }
        ],
        "explanations": [
            {
                "item_id": "fake-id",
                "outfit_id": None,
                "explanation": "Shopping suggestions address category gaps.",
            }
        ],
        "confidence": 0.8,
    }
    validator = ResponseValidator()

    result = validator.validate_and_repair(
        json.dumps(payload),
        ValidationContext(
            intent=AdelleIntent.SHOPPING_RECOMMENDATION,
            allowed_item_ids=frozenset({KNOWN_ITEM_ID}),
            allowed_outfit_ids=frozenset(),
        ),
    )

    assert result.output.recommended_item_ids == [KNOWN_ITEM_ID]
    assert result.output.shopping_recommendations[0].suggestion == "Beige chinos"


def test_response_validator_raises_on_invalid_json() -> None:
    """Non-JSON LLM output raises InvalidAIResponseError."""
    validator = ResponseValidator()

    with pytest.raises(InvalidAIResponseError):
        validator.validate_and_repair("not-json", _validation_context())


def test_response_validator_adds_missing_explanations() -> None:
    """Recommended entities receive fallback explanations when missing."""
    payload = {
        "assistant_message": "Use this outfit.",
        "recommended_item_ids": [str(KNOWN_ITEM_ID)],
        "recommended_outfit_ids": [str(KNOWN_OUTFIT_ID)],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [],
        "confidence": 0.6,
    }
    validator = ResponseValidator()

    result = validator.validate_and_repair(json.dumps(payload), _validation_context())

    assert result.repaired is True
    explained_items = {
        entry.item_id for entry in result.output.explanations if entry.item_id is not None
    }
    explained_outfits = {
        entry.outfit_id for entry in result.output.explanations if entry.outfit_id is not None
    }
    assert KNOWN_ITEM_ID in explained_items
    assert KNOWN_OUTFIT_ID in explained_outfits


def test_response_validator_raises_when_assistant_message_missing() -> None:
    """Empty assistant messages cannot be repaired."""
    payload = {
        "assistant_message": "   ",
        "recommended_item_ids": [],
        "recommended_outfit_ids": [],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [],
        "confidence": None,
    }
    validator = ResponseValidator()

    with pytest.raises(AIResponseValidationError):
        validator.validate_and_repair(json.dumps(payload), _validation_context())


def test_response_validator_replaces_malformed_hebrew_style_answer() -> None:
    payload = {
        "assistant_message": "אני רוצה לראש, 3-4 סטים.",
        "recommended_item_ids": [],
        "recommended_outfit_ids": [],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [],
        "confidence": 0.7,
    }
    validator = ResponseValidator()

    result = validator.validate_and_repair(
        json.dumps(payload, ensure_ascii=False),
        _style_context("איזה צבעים הולכים עם שמלה לבנה?"),
    )

    assert result.repaired is True
    assert result.output.assistant_message != payload["assistant_message"]
    assert "לראש" not in result.output.assistant_message
    assert result.output.assistant_message.strip()


@pytest.mark.parametrize(
    "assistant_message",
    [
        "כן.",
        "תלוי.",
        "שחור, לבן וזהב יעבדו יפה.",
        "אפשר 3-4 שילובים: שחור, לבן, זהב או ורוד עדין.",
    ],
)
def test_response_validator_preserves_valid_short_hebrew_style_answers(assistant_message: str) -> None:
    payload = {
        "assistant_message": assistant_message,
        "recommended_item_ids": [],
        "recommended_outfit_ids": [],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [],
        "confidence": 0.7,
    }
    result = ResponseValidator().validate_and_repair(
        json.dumps(payload, ensure_ascii=False),
        _style_context("זה מתאים?"),
    )
    assert result.output.assistant_message == assistant_message


@pytest.mark.parametrize(
    "assistant_message",
    [
        "שחור ולבן עם",
        "אלגנטי אלגנטי אלגנטי אלגנטי",
        '{"assistant_message":"ok","recommended_item_ids":[]}',
        "recommended_item_ids: []",
        "אני רוצה לראש, 3-4 סטים.",
    ],
)
def test_response_validator_replaces_unusable_hebrew_style_answers(assistant_message: str) -> None:
    payload = {
        "assistant_message": assistant_message,
        "recommended_item_ids": [],
        "recommended_outfit_ids": [],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [],
        "confidence": 0.7,
    }
    result = ResponseValidator().validate_and_repair(
        json.dumps(payload, ensure_ascii=False),
        _style_context("איזה צבעים יתאימו?"),
    )
    assert result.output.assistant_message != assistant_message
    assert result.output.assistant_message.strip()
