"""Normalize recoverable LLM JSON payloads before strict Pydantic validation."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# Top-level list fields on AdellePromptOutput / AdelleStructuredResponse.
_TOP_LEVEL_LIST_FIELDS: frozenset[str] = frozenset(
    {
        "recommended_item_ids",
        "recommended_outfit_ids",
        "missing_categories",
        "shopping_recommendations",
        "explanations",
        "item_recommendations",
        "outfit_recommendations",
    }
)

# Nested list fields inside structured objects.
_NESTED_LIST_FIELDS: frozenset[str] = frozenset(
    {
        "related_styles",
        "generated_from",
        "match_factors",
        "influencing_item_ids",
        "style_profiles_used",
        "colors_considered",
        "preferences_considered",
        "colors_influenced",
        "missing_categories",
        "color_imbalances",
        "missing_seasonal_items",
        "duplicate_categories",
        "gaps",
        "item_ids",
    }
)

# Object fields where null should become an empty dict before downstream repair.
_NULLABLE_OBJECT_FIELDS: frozenset[str] = frozenset(
    {
        "confidence_breakdown",
        "explainability",
        "wardrobe_gaps",
        "generated_outfit",
        "fashion_scores",
    }
)

_EXPLANATION_TEXT_ALIASES: tuple[str, ...] = (
    "explanation",
    "reasoning",
    "summary",
    "text",
    "message",
    "rationale",
)


def normalize_response_payload(payload: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Repair harmless null or missing collection fields before schema validation."""
    normalized = dict(payload)
    repairs: list[str] = []

    for field_name in _TOP_LEVEL_LIST_FIELDS:
        if field_name not in normalized or normalized.get(field_name) is None:
            normalized[field_name] = []
            repairs.append(f"normalized_list:{field_name}")

    for object_field in _NULLABLE_OBJECT_FIELDS:
        if normalized.get(object_field) is None:
            normalized.pop(object_field, None)

    for collection_key in ("item_recommendations", "outfit_recommendations", "shopping_recommendations", "explanations"):
        entries = normalized.get(collection_key)
        if isinstance(entries, list):
            normalized[collection_key] = [
                _normalize_collection_entry(collection_key, entry)
                if isinstance(entry, dict)
                else entry
                for entry in entries
            ]

    wardrobe_gaps = normalized.get("wardrobe_gaps")
    if isinstance(wardrobe_gaps, dict):
        normalized["wardrobe_gaps"] = _normalize_wardrobe_gaps(wardrobe_gaps, repairs)

    confidence = normalized.get("confidence")
    if confidence is None:
        normalized["confidence"] = 0.0
        repairs.append("defaulted_null_confidence")
    elif isinstance(confidence, (int, float)):
        clamped = max(0.0, min(1.0, float(confidence)))
        if clamped != confidence:
            normalized["confidence"] = clamped
            repairs.append("clamped_confidence")

    breakdown = normalized.get("confidence_breakdown")
    if isinstance(breakdown, dict):
        normalized["confidence_breakdown"] = _normalize_confidence_breakdown(breakdown, repairs)

    explainability = normalized.get("explainability")
    if isinstance(explainability, dict):
        normalized["explainability"] = _normalize_nested_object(explainability)

    _ensure_assistant_message(normalized, repairs)

    if repairs:
        logger.info(
            "response_payload_normalized repair_count=%d repairs=%s",
            len(repairs),
            repairs[:12],
        )

    return normalized, repairs


_ASSISTANT_MESSAGE_ALIASES: tuple[str, ...] = (
    "assistant_message",
    "message",
    "caption",
    "reply",
    "answer",
    "text",
)

_DEFAULT_ASSISTANT_MESSAGE = (
    "אני איתך. ספרי לי עוד על האירוע או מצב הרוח, ואבנה לוק מהארון."
)


def _ensure_assistant_message(payload: dict[str, Any], repairs: list[str]) -> None:
    """Guarantee assistant_message is a non-empty string before Pydantic validation."""
    current = payload.get("assistant_message")
    if isinstance(current, str) and current.strip():
        payload["assistant_message"] = current.strip()
        return

    for key in _ASSISTANT_MESSAGE_ALIASES:
        if key == "assistant_message":
            continue
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            payload["assistant_message"] = value.strip()
            repairs.append(f"defaulted_assistant_message_from:{key}")
            return

    for nested_key in ("response", "output"):
        nested = payload.get(nested_key)
        if isinstance(nested, dict):
            nested_message = nested.get("assistant_message")
            if isinstance(nested_message, str) and nested_message.strip():
                payload["assistant_message"] = nested_message.strip()
                repairs.append("defaulted_assistant_message_from_nested")
                return

    payload["assistant_message"] = _DEFAULT_ASSISTANT_MESSAGE
    repairs.append("defaulted_missing_assistant_message")


def assistant_message_was_blank(payload: dict[str, Any]) -> bool:
    """True when the model sent an empty assistant_message rather than omitting it."""
    if "assistant_message" not in payload:
        return False
    current = payload.get("assistant_message")
    return not (isinstance(current, str) and current.strip())


def _normalize_wardrobe_gaps(gaps: dict[str, Any], repairs: list[str]) -> dict[str, Any]:
    normalized = dict(gaps)
    for field_name in (
        "missing_categories",
        "color_imbalances",
        "missing_seasonal_items",
        "duplicate_categories",
        "gaps",
    ):
        if normalized.get(field_name) is None:
            normalized[field_name] = []
            repairs.append(f"normalized_null_list:wardrobe_gaps.{field_name}")
    return normalized


def _normalize_confidence_breakdown(breakdown: dict[str, Any], repairs: list[str]) -> dict[str, Any]:
    normalized = dict(breakdown)
    if normalized.get("overall_confidence") is None:
        normalized["overall_confidence"] = 0.0
        repairs.append("defaulted_confidence_breakdown.overall_confidence")
    for score_key in (
        "overall_confidence",
        "style_confidence",
        "color_confidence",
        "occasion_confidence",
    ):
        score = normalized.get(score_key)
        if isinstance(score, (int, float)):
            normalized[score_key] = max(0.0, min(1.0, float(score)))
    return normalized


def _normalize_collection_entry(collection_key: str, entry: dict[str, Any]) -> dict[str, Any]:
    if collection_key == "explanations":
        return _normalize_explanation_entry(entry)
    if collection_key == "item_recommendations":
        return _normalize_item_recommendation_entry(entry)
    if collection_key == "outfit_recommendations":
        return _normalize_outfit_recommendation_entry(entry)
    return _normalize_nested_object(entry)


def _derive_explanation_text(entry: dict[str, Any]) -> str:
    for field_name in _EXPLANATION_TEXT_ALIASES:
        value = entry.get(field_name)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _normalize_explanation_entry(entry: dict[str, Any]) -> dict[str, Any]:
    normalized = _normalize_nested_object(entry)
    if not str(normalized.get("explanation", "")).strip():
        derived = _derive_explanation_text(normalized)
        if derived:
            normalized["explanation"] = derived
        else:
            normalized.setdefault("explanation", "")
    return normalized


def _normalize_item_recommendation_entry(entry: dict[str, Any]) -> dict[str, Any]:
    normalized = _normalize_nested_object(entry)
    if normalized.get("recommendation_score") is None:
        normalized["recommendation_score"] = 0.5
    if normalized.get("confidence") is None:
        normalized["confidence"] = 0.7
    if not normalized.get("recommendation_priority"):
        normalized["recommendation_priority"] = "medium"
    if not str(normalized.get("explanation", "")).strip():
        normalized["explanation"] = _derive_explanation_text(normalized)
    return normalized


def _normalize_outfit_recommendation_entry(entry: dict[str, Any]) -> dict[str, Any]:
    normalized = _normalize_nested_object(entry)
    for score_field in (
        "overall_score",
        "style_score",
        "color_score",
        "season_score",
        "occasion_score",
    ):
        if normalized.get(score_field) is None:
            normalized[score_field] = 0.5
    if not str(normalized.get("explanation", "")).strip():
        normalized["explanation"] = _derive_explanation_text(normalized)
    return normalized


def _normalize_nested_object(value: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(value)
    for field_name in _NESTED_LIST_FIELDS:
        if normalized.get(field_name) is None:
            normalized[field_name] = []
    return normalized
