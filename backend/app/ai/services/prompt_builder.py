"""Deterministic prompt assembly for Adèle LLM requests."""

from __future__ import annotations

from app.ai.language_policy import PRODUCT_LANGUAGE_RULE

import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.ai.gateway.base import LLMCompletionRequest, LLMMessage
from app.ai.intelligence.schemas import StylistBrief
from app.ai.prompts.examples.library import FewShotExample
from app.ai.prompts.registry import PromptRegistry
from app.ai.rag.schemas import RetrievedDocument
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import WardrobeContext

STYLE_QA_SYSTEM = (
    "You are Adèle, a concise personal fashion stylist.\n"
    "Answer the user's fashion question using the supplied fashion knowledge.\n"
    "Respond in the requested language as plain text only.\n"
    "Do not invent current trends or weather.\n"
    "Do not output outfit UUIDs, wardrobe IDs, or JSON.\n"
    "Two to five sentences. Conditional advice when the situation matters.\n"
)

def bounded_style_num_ctx(prompt_chars: int) -> int:
    """Size llama context from measured prompt, never the 8192 chat default."""
    approx_tokens = max(1, prompt_chars // 3) + 192
    if approx_tokens <= 1400:
        return 2048
    if approx_tokens <= 2400:
        return 3072
    return 4096


@dataclass(frozen=True)
class PromptSection:
    """Single ordered section within a composed prompt."""

    title: str
    body: str


@dataclass(frozen=True)
class PromptBuildInput:
    """Inputs required to assemble an Adèle completion request."""

    intent: AdelleIntent
    wardrobe_context: WardrobeContext
    user_message: str
    retrieved_documents: tuple[RetrievedDocument, ...] = ()
    stylist_brief: StylistBrief | None = None
    few_shot_examples: tuple[FewShotExample, ...] = ()
    selected_item_ids: tuple[UUID, ...] = ()
    compact_mode: bool = False
    style_qa: bool = False
    locale: str | None = None


class PromptBuilder:
    """Assembles ordered, deterministic prompt sections for Adèle."""

    _USER_TURN_SECTION_ORDER: tuple[str, ...] = (
        "Stylist Brief",
        "Few-Shot Examples",
        "Retrieved Knowledge",
        "Wardrobe Context",
        "Current User Message",
    )

    def __init__(self, prompt_registry: PromptRegistry) -> None:
        self._prompt_registry = prompt_registry

    def build_completion_request(
        self,
        prompt_input: PromptBuildInput,
        *,
        temperature: float = 0.4,
        max_output_tokens: int | None = None,
    ) -> LLMCompletionRequest:
        """Build the full LLM message list for an Adèle request."""
        if prompt_input.style_qa or prompt_input.intent == AdelleIntent.STYLE_QUESTION:
            return self._build_style_qa_request(
                prompt_input,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )
        system_content = self._prompt_registry.build_system_message(
            prompt_input.intent,
            locale=prompt_input.locale,
        )
        messages: list[LLMMessage] = [
            LLMMessage(role="system", content=system_content),
        ]

        history = prompt_input.wardrobe_context.conversation_history
        if prompt_input.compact_mode:
            history = history[-4:]
        else:
            history = history[-6:]
        for entry in history:
            messages.append(LLMMessage(role=entry.role, content=entry.content))

        user_turn = self._build_user_turn(prompt_input)
        messages.append(LLMMessage(role="user", content=user_turn))

        return LLMCompletionRequest(
            messages=tuple(messages),
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )

    def _build_style_qa_request(
        self,
        prompt_input: PromptBuildInput,
        *,
        temperature: float,
        max_output_tokens: int | None,
    ) -> LLMCompletionRequest:
        knowledge = self._serialize_retrieved_documents(prompt_input.retrieved_documents)
        language = _output_language_instruction(prompt_input)
        user_turn = self._assemble_sections(
            [
                PromptSection(title="Fashion Knowledge", body=knowledge),
                PromptSection(title="Output Language", body=language),
                PromptSection(
                    title="Question",
                    body=prompt_input.user_message.strip(),
                ),
            ]
        )
        messages = (
            LLMMessage(role="system", content=STYLE_QA_SYSTEM),
            LLMMessage(role="user", content=user_turn),
        )
        prompt_chars = sum(len(message.content) for message in messages)
        return LLMCompletionRequest(
            messages=messages,
            temperature=temperature,
            max_output_tokens=max_output_tokens or 160,
            num_ctx=bounded_style_num_ctx(prompt_chars),
            timeout_seconds=45.0,
            json_schema=None,
            response_format=None,
            purpose="style_qa",
        )

    def _build_user_turn(self, prompt_input: PromptBuildInput) -> str:
        """Compose the final user turn from ordered context sections."""
        context_payload = self._compact_wardrobe_payload(prompt_input)
        sections = [
            PromptSection(
                title="Stylist Brief",
                body=self._serialize_stylist_brief(
                    prompt_input.stylist_brief,
                    compact=prompt_input.compact_mode,
                ),
            ),
        ]
        if not prompt_input.compact_mode:
            sections.append(
                PromptSection(
                    title="Few-Shot Examples",
                    body=self._serialize_few_shot_examples(prompt_input.few_shot_examples),
                )
            )
            sections.append(
                PromptSection(
                    title="Retrieved Knowledge",
                    body=self._serialize_retrieved_documents(prompt_input.retrieved_documents),
                )
            )
        sections.extend(
            [
                PromptSection(
                    title="Wardrobe Context",
                    body=self._serialize_json(context_payload),
                ),
                PromptSection(
                    title="Output Language",
                    body=_output_language_instruction(prompt_input),
                ),
                PromptSection(
                    title="Current User Message",
                    body=prompt_input.user_message.strip(),
                ),
            ]
        )
        return self._assemble_sections(sections)

    @staticmethod
    def _compact_wardrobe_payload(prompt_input: PromptBuildInput) -> dict[str, Any]:
        payload = prompt_input.wardrobe_context.to_llm_payload()
        if not prompt_input.compact_mode:
            return payload
        selected = {str(item_id) for item_id in prompt_input.selected_item_ids}
        slim_keys = ("id", "name", "category", "color")
        max_items = 16
        for key in ("wardrobe_items", "favorite_items", "recently_added"):
            items = payload.get(key)
            if not isinstance(items, list):
                continue
            slim: list[dict[str, Any]] = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                if selected and str(item.get("id")) not in selected:
                    continue
                slim.append({field: item.get(field) for field in slim_keys})
                if not selected and len(slim) >= max_items:
                    break
            payload[key] = slim
        payload.pop("style_knowledge", None)
        payload.pop("learned_preferences", None)
        payload.pop("conversation_history", None)
        return payload

    @staticmethod
    def _serialize_retrieved_documents(
        documents: tuple[RetrievedDocument, ...],
    ) -> str:
        if not documents:
            return "No additional retrieved knowledge was required for this request."
        rendered: list[dict[str, object]] = []
        for document in documents:
            rendered.append(
                {
                    "collection": document.collection,
                    "score": round(document.score, 4),
                    "text": document.text,
                    "metadata": document.metadata,
                }
            )
        return PromptBuilder._serialize_json({"documents": rendered})

    @staticmethod
    def _serialize_stylist_brief(
        stylist_brief: StylistBrief | None,
        *,
        compact: bool = False,
    ) -> str:
        if stylist_brief is None:
            return "No stylist brief was generated for this request."
        if compact:
            return PromptBuilder._serialize_json(
                stylist_brief.to_caption_prompt_payload()
            )
        return PromptBuilder._serialize_json(stylist_brief.to_prompt_payload())

    @staticmethod
    def _serialize_few_shot_examples(examples: tuple[FewShotExample, ...]) -> str:
        # Keep historical multilingual examples available for future locales,
        # but do not teach a conflicting response language in the English product.
        examples = tuple(example for example in examples if not any(
            "\u0590" <= char <= "\u05ff" for char in example.assistant_message
        ))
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
        return PromptBuilder._serialize_json({"examples": rendered})

    @classmethod
    def _assemble_sections(cls, sections: list[PromptSection]) -> str:
        """Render ordered prompt sections into a single user message."""
        rendered: list[str] = []
        for section in sections:
            rendered.append(f"## {section.title}\n{section.body}")
        return "\n\n".join(rendered)

    @staticmethod
    def _serialize_json(payload: dict[str, Any]) -> str:
        """Serialize a payload deterministically for prompt injection."""
        return json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))


def _output_language_instruction(prompt_input: PromptBuildInput) -> str:
    """Current product language, independent of user text and stored names."""
    return PRODUCT_LANGUAGE_RULE
