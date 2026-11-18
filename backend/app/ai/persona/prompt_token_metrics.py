"""Token accounting for Adèle main LLM prompts (measurement only)."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from typing import Any
from uuid import UUID

from app.ai.gateway.base import LLMCompletionRequest
from app.ai.intelligence.schemas import StylistBrief
from app.ai.prompts.examples.library import FewShotExample
from app.ai.rag.schemas import RetrievedDocument
from app.ai.schemas.wardrobe_context import WardrobeContext

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PromptTokenBreakdown:
    """Token counts for each major section of the main LLM prompt."""

    system_prompt_tokens: int
    wardrobe_context_tokens: int
    conversation_history_tokens: int
    rag_tokens: int
    fashion_reasoning_tokens: int
    user_message_tokens: int
    few_shot_tokens: int
    stylist_brief_tokens: int
    total_input_tokens: int
    output_tokens: int = 0
    estimator: str = "chars_div_4"

    def with_output(self, output_text: str) -> PromptTokenBreakdown:
        """Return a copy that includes estimated output tokens."""
        return PromptTokenBreakdown(
            system_prompt_tokens=self.system_prompt_tokens,
            wardrobe_context_tokens=self.wardrobe_context_tokens,
            conversation_history_tokens=self.conversation_history_tokens,
            rag_tokens=self.rag_tokens,
            fashion_reasoning_tokens=self.fashion_reasoning_tokens,
            user_message_tokens=self.user_message_tokens,
            few_shot_tokens=self.few_shot_tokens,
            stylist_brief_tokens=self.stylist_brief_tokens,
            total_input_tokens=self.total_input_tokens,
            output_tokens=estimate_tokens(output_text),
            estimator=self.estimator,
        )

    def as_log_extra(self) -> dict[str, Any]:
        """Serialize for structured logging."""
        return asdict(self)


def estimate_tokens(text: str) -> int:
    """Estimate token count with a stable chars/4 heuristic.

    This is intentionally tokenizer-agnostic so instrumentation never depends on
    an external vocabulary. Relative section sizes remain comparable across runs.
    """
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def _serialize_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))


def _fashion_reasoning_text(stylist_brief: StylistBrief | None) -> str:
    if stylist_brief is None:
        return ""
    payload = {
        "applied_fashion_principles": list(stylist_brief.applied_fashion_principles),
        "fashion_reasoning_explanation": stylist_brief.fashion_reasoning_explanation,
        "fashion_reasoning_confidence": stylist_brief.fashion_reasoning_confidence,
    }
    return _serialize_json(payload)


def _stylist_brief_text(
    stylist_brief: StylistBrief | None,
    *,
    compact: bool,
) -> str:
    if stylist_brief is None:
        return "No stylist brief was generated for this request."
    if compact:
        return _serialize_json(stylist_brief.to_caption_prompt_payload())
    return _serialize_json(stylist_brief.to_prompt_payload())


def _retrieved_documents_text(documents: tuple[RetrievedDocument, ...]) -> str:
    if not documents:
        return "No additional retrieved knowledge was required for this request."
    rendered = [
        {
            "collection": document.collection,
            "score": round(document.score, 4),
            "text": document.text,
            "metadata": document.metadata,
        }
        for document in documents
    ]
    return _serialize_json({"documents": rendered})


def _few_shot_text(examples: tuple[FewShotExample, ...], *, compact: bool) -> str:
    if compact:
        return ""
    if not examples:
        return "No few-shot examples were selected for this request."
    rendered = [
        {
            "id": example.id,
            "user_message": example.user_message,
            "assistant_message": example.assistant_message,
        }
        for example in examples
    ]
    return _serialize_json({"examples": rendered})


def _compact_wardrobe_payload(
    wardrobe_context: WardrobeContext,
    *,
    selected_item_ids: tuple[UUID, ...],
    compact_mode: bool,
) -> dict[str, Any]:
    payload = wardrobe_context.to_llm_payload()
    if not compact_mode or not selected_item_ids:
        return payload
    selected = {str(item_id) for item_id in selected_item_ids}
    for key in ("wardrobe_items", "favorite_items", "recently_added"):
        items = payload.get(key)
        if isinstance(items, list):
            payload[key] = [
                item
                for item in items
                if isinstance(item, dict) and str(item.get("id")) in selected
            ]
    return payload


def measure_prompt_tokens(
    *,
    system_content: str,
    wardrobe_context: WardrobeContext,
    user_message: str,
    retrieved_documents: tuple[RetrievedDocument, ...] = (),
    stylist_brief: StylistBrief | None = None,
    few_shot_examples: tuple[FewShotExample, ...] = (),
    selected_item_ids: tuple[UUID, ...] = (),
    compact_mode: bool = False,
    completion_request: LLMCompletionRequest | None = None,
) -> PromptTokenBreakdown:
    """Measure section token counts for the main Adèle completion prompt."""
    history_text = "\n".join(
        entry.content for entry in wardrobe_context.conversation_history
    )
    wardrobe_text = _serialize_json(
        _compact_wardrobe_payload(
            wardrobe_context,
            selected_item_ids=selected_item_ids,
            compact_mode=compact_mode,
        )
    )
    rag_text = _retrieved_documents_text(retrieved_documents)
    brief_text = _stylist_brief_text(stylist_brief, compact=compact_mode)
    fashion_text = _fashion_reasoning_text(stylist_brief)
    few_shot_text = _few_shot_text(few_shot_examples, compact=compact_mode)
    user_text = user_message.strip()

    if completion_request is not None:
        total_input = sum(estimate_tokens(message.content) for message in completion_request.messages)
    else:
        total_input = (
            estimate_tokens(system_content)
            + estimate_tokens(history_text)
            + estimate_tokens(brief_text)
            + estimate_tokens(few_shot_text)
            + estimate_tokens(rag_text)
            + estimate_tokens(wardrobe_text)
            + estimate_tokens(user_text)
        )

    return PromptTokenBreakdown(
        system_prompt_tokens=estimate_tokens(system_content),
        wardrobe_context_tokens=estimate_tokens(wardrobe_text),
        conversation_history_tokens=estimate_tokens(history_text),
        rag_tokens=estimate_tokens(rag_text),
        fashion_reasoning_tokens=estimate_tokens(fashion_text),
        user_message_tokens=estimate_tokens(user_text),
        few_shot_tokens=estimate_tokens(few_shot_text),
        stylist_brief_tokens=estimate_tokens(brief_text),
        total_input_tokens=total_input,
    )


def log_prompt_token_breakdown(
    breakdown: PromptTokenBreakdown,
    *,
    conversation_id: UUID | str,
    intent: str,
    compact_mode: bool,
    attempt: int = 1,
) -> None:
    """Emit structured prompt token measurements."""
    extra = {
        "conversation_id": str(conversation_id),
        "intent": intent,
        "compact_mode": compact_mode,
        "attempt": attempt,
        **breakdown.as_log_extra(),
    }
    logger.info("adelle_prompt_tokens", extra=extra)
