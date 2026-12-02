"""User-facing text must not leak planner candidate labels."""

import json
from uuid import UUID

from app.ai.prompts.registry import PromptRegistry
from app.ai.providers.fashion_ollama import _COMPOSE_PROMPT
from app.ai.schemas.intent import AdelleIntent
from app.ai.services.response_validator import ResponseValidator, ValidationContext
from app.ai.services.user_facing_text import sanitize_user_facing_text

KNOWN_ITEM_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")


def test_sanitizer_removes_candidate_labels() -> None:
    leaked = "C2 is more suitable for dinner, while C1 feels too casual."
    cleaned = sanitize_user_facing_text(leaked)
    assert "C1" not in cleaned
    assert "C2" not in cleaned
    assert "candidate" not in cleaned.lower()


def test_prompts_forbid_internal_candidate_labels() -> None:
    system = PromptRegistry().build_system_message(AdelleIntent.OUTFIT_RECOMMENDATION)
    assert "Never mention internal candidate labels" in system
    assert "never mention internal candidate labels" in _COMPOSE_PROMPT


def test_response_pipeline_strips_candidate_labels() -> None:
    payload = {
        "assistant_message": "C2 is more suitable for dinner, while C1 feels too casual.",
        "recommended_item_ids": [str(KNOWN_ITEM_ID)],
        "recommended_outfit_ids": [],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [
            {
                "item_id": str(KNOWN_ITEM_ID),
                "outfit_id": None,
                "explanation": "C1 loses because C2 has better proportion.",
            }
        ],
        "confidence": 0.8,
    }
    context = ValidationContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        allowed_item_ids=frozenset({KNOWN_ITEM_ID}),
        allowed_outfit_ids=frozenset(),
        locked_outfit_item_ids=(KNOWN_ITEM_ID,),
        locked_outfit_reasoning_summary="C2 is more suitable while C1 is not.",
    )
    result = ResponseValidator().validate_and_repair(json.dumps(payload), context)
    message = result.output.assistant_message
    summary = result.output.generated_outfit.reasoning_summary if result.output.generated_outfit else ""
    explanations = " ".join(entry.explanation for entry in result.output.explanations)
    for text in (message, summary or "", explanations):
        assert "C1" not in text
        assert "C2" not in text
