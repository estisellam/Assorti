"""Classify style questions and decide knowledge vs LLM vs wardrobe inspection."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from app.ai.schemas.wardrobe_context import ConversationHistoryEntry

# Bumped when style routing/follow-up behavior changes; exposed on /health.
ROUTING_REVISION = "2026-09-25-closure-3"


class StyleQuestionType(str, Enum):
    COLOR_KNOWLEDGE = "color_knowledge"
    DRESS_CODE = "dress_code"
    COMPATIBILITY = "compatibility"
    SILHOUETTE = "silhouette"
    MATERIAL = "material"
    COORDINATION = "coordination"
    GENERAL_ADVICE = "general_advice"
    WARDROBE_SPECIFIC = "wardrobe_specific"
    OUTFIT_EXPLANATION = "outfit_explanation"
    REASONING = "reasoning"


class StyleAnswerPath(str, Enum):
    KNOWLEDGE = "knowledge"
    LLM = "llm"
    WARDROBE_INSPECT = "wardrobe_inspect"
    EXPLAIN_OUTFIT = "explain_outfit"


@dataclass(frozen=True)
class StyleQuestionPlan:
    question_type: StyleQuestionType
    answer_path: StyleAnswerPath
    requires_wardrobe: bool
    requires_rag: bool
    requires_llm: bool
    response_language: str
    knowledge_domains: tuple[str, ...]
    topic: str
    follow_up: bool = False


_WARDROBE_MARKERS = (
    "מהארון",
    "בארון",
    "from my wardrobe",
    "in my wardrobe",
    "my wardrobe",
    "מה מהארון",
    "עם הפריט",
)
_PERSONAL_GARMENT = (
    re.compile(r"\bmy\s+(red|black|white|navy|pink)?\s*(top|dress|skirt|shoes|sneakers|jeans)\b", re.I),
    re.compile(r"(החולצה|השמלה|הנעליים|הנעל|החצאית|הג['׳]?ינס|הסניקרס|הסניקר).{0,12}שלי"),
    re.compile(r"שלי\s+(החולצה|השמלה|הנעליים|הסניקרס)"),
)
_EXPLAIN = (
    re.compile(r"למה\s+בחר"),
    re.compile(r"למה\s+הצבע"),
    re.compile(r"למה\s+הנעל"),
    re.compile(r"למה\s+הצבעים"),
    re.compile(r"\bwhy\s+(did\s+you\s+)?(choose|pick|select)\b", re.I),
    re.compile(r"\bwhy\s+these\b", re.I),
    re.compile(r"\bwhy\s+(the\s+)?(shoes|colors|colours|bag)\b", re.I),
    re.compile(r"why do these colors", re.I),
)
_COLOR = (
    re.compile(r"צבעים?\s+מתאימ"),
    re.compile(r"איזה\s+צבע"),
    re.compile(r"\bwhat\s+colou?rs?\s+work\b", re.I),
    re.compile(r"\bcolou?rs?\s+work\s+with\b", re.I),
    re.compile(r"\bpair(?:s|ing)?\s+with\b", re.I),
)
_DRESS_CODE = (
    re.compile(r"הבדל\s+בין"),
    re.compile(r"סמארט\s*קז"),
    re.compile(r"\bsmart\s*casual\b", re.I),
    re.compile(r"\bdifference\s+between\b", re.I),
    re.compile(r"מה\s+זה\s+(קז|סמארט)"),
    re.compile(r"\bwhat\s+is\s+(casual|smart casual)\b", re.I),
)
_COMPAT = (
    re.compile(r"האם.{0,24}מתאימ"),
    re.compile(r"\bcan\s+.+\s+work\s+with\b", re.I),
    re.compile(r"\bdoes\s+.+\s+work\s+with\b", re.I),
    re.compile(r"לשלב\s+פסים"),
    re.compile(r"mix\s+stripes", re.I),
)
_COORD = (
    re.compile(r"איזה\s+תיק"),
    re.compile(r"איזה\s+חלק\s+עליון"),
    re.compile(r"\bwhat\s+bag\b", re.I),
    re.compile(r"\bwhat\s+top\s+works\b", re.I),
)
_MATERIAL = (
    re.compile(r"סאטן|סריג|satin|knit|silk|denim"),
)
_SILHOUETTE = (
    re.compile(r"מכנס\s+רחב|wide[- ]leg|silhouette|גזרה"),
)
_ADVICE = (
    re.compile(r"איך\s+להפוך"),
    re.compile(r"יותר\s+אלגנט"),
    re.compile(r"יותר\s+מעניין"),
    re.compile(r"\bhow\s+can\s+i\s+make\b", re.I),
    re.compile(r"more\s+elegant", re.I),
    re.compile(r"more\s+interesting", re.I),
)
_REASONING = (
    re.compile(r"\bאו\b"),
    re.compile(r"\bor\b", re.I),
    re.compile(r"יותר\s+מתאים"),
    re.compile(r"which\s+is\s+better", re.I),
)
_FOLLOW_UP = (
    re.compile(r"^ומה\s+עם"),
    re.compile(r"^ומה\s+אם"),
    re.compile(r"^ואם"),
    re.compile(r"^and\s+what\s+about\b", re.I),
    re.compile(r"^what\s+about\b", re.I),
    re.compile(r"^and\s+if\b", re.I),
    re.compile(r"^and\s+what\s+if\b", re.I),
)


def _wardrobe_specific(message: str) -> bool:
    lowered = message.lower()
    if any(marker in lowered or marker in message for marker in _WARDROBE_MARKERS):
        return True
    return any(pattern.search(message) for pattern in _PERSONAL_GARMENT)


def _last_style_topic(history: list[ConversationHistoryEntry]) -> StyleQuestionType | None:
    for entry in reversed(history):
        if entry.role != "user":
            continue
        if any(pattern.search(entry.content.strip()) for pattern in _FOLLOW_UP):
            continue
        plan = classify_style_question(entry.content, history=[], has_active_outfit=False)
        return plan.question_type
    return None


def classify_style_question(
    message: str,
    *,
    history: list[ConversationHistoryEntry] | None = None,
    has_active_outfit: bool = False,
    locale: str | None = None,
) -> StyleQuestionPlan:
    """Map a style question onto a routing plan. Phrase-agnostic patterns, not eval hardcodes."""
    text = (message or "").strip()
    from app.ai.services.response_language import resolve_response_language

    language = resolve_response_language(content=text, ui_locale=locale).resolved_response_language
    history = history or []
    follow_up = any(pattern.search(text) for pattern in _FOLLOW_UP)

    if any(pattern.search(text) for pattern in _EXPLAIN) and has_active_outfit:
        return StyleQuestionPlan(
            question_type=StyleQuestionType.OUTFIT_EXPLANATION,
            answer_path=StyleAnswerPath.EXPLAIN_OUTFIT,
            requires_wardrobe=True,
            requires_rag=False,
            requires_llm=False,
            response_language=language,
            knowledge_domains=("active_outfit",),
            topic="outfit_explanation",
        )

    wardrobe = _wardrobe_specific(text)
    if wardrobe and any(pattern.search(text) for pattern in _REASONING):
        return StyleQuestionPlan(
            question_type=StyleQuestionType.REASONING,
            answer_path=StyleAnswerPath.LLM,
            requires_wardrobe=True,
            requires_rag=True,
            requires_llm=True,
            response_language=language,
            knowledge_domains=("wardrobe", "dress_code", "color_theory"),
            topic="personal_tradeoff",
        )

    if wardrobe:
        return StyleQuestionPlan(
            question_type=StyleQuestionType.WARDROBE_SPECIFIC,
            answer_path=StyleAnswerPath.WARDROBE_INSPECT,
            requires_wardrobe=True,
            requires_rag=False,
            requires_llm=False,
            response_language=language,
            knowledge_domains=("wardrobe", "color_theory"),
            topic="wardrobe_match",
        )

    inherited: StyleQuestionType | None = None
    if follow_up:
        inherited = _last_style_topic(history)

    if inherited == StyleQuestionType.COLOR_KNOWLEDGE or any(pattern.search(text) for pattern in _COLOR):
        return StyleQuestionPlan(
            question_type=StyleQuestionType.COLOR_KNOWLEDGE,
            answer_path=StyleAnswerPath.KNOWLEDGE,
            requires_wardrobe=False,
            requires_rag=False,
            requires_llm=False,
            response_language=language,
            knowledge_domains=("color_theory",),
            topic="color_pairing",
            follow_up=follow_up,
        )
    if inherited == StyleQuestionType.DRESS_CODE or any(pattern.search(text) for pattern in _DRESS_CODE):
        return StyleQuestionPlan(
            question_type=StyleQuestionType.DRESS_CODE,
            answer_path=StyleAnswerPath.KNOWLEDGE,
            requires_wardrobe=False,
            requires_rag=False,
            requires_llm=False,
            response_language=language,
            knowledge_domains=("dress_code",),
            topic="dress_code",
            follow_up=follow_up,
        )
    if inherited == StyleQuestionType.COMPATIBILITY or any(pattern.search(text) for pattern in _COMPAT):
        return StyleQuestionPlan(
            question_type=StyleQuestionType.COMPATIBILITY,
            answer_path=StyleAnswerPath.KNOWLEDGE,
            requires_wardrobe=False,
            requires_rag=False,
            requires_llm=False,
            response_language=language,
            knowledge_domains=("dress_code", "style_theory"),
            topic="compatibility",
            follow_up=follow_up,
        )
    if inherited == StyleQuestionType.GENERAL_ADVICE or any(pattern.search(text) for pattern in _ADVICE):
        return StyleQuestionPlan(
            question_type=StyleQuestionType.GENERAL_ADVICE,
            answer_path=StyleAnswerPath.KNOWLEDGE,
            requires_wardrobe=False,
            requires_rag=False,
            requires_llm=False,
            response_language=language,
            knowledge_domains=("dress_code", "style_theory"),
            topic="advice",
            follow_up=follow_up,
        )
    if inherited == StyleQuestionType.COORDINATION or any(pattern.search(text) for pattern in _COORD):
        domain = "silhouette" if any(pattern.search(text) for pattern in _SILHOUETTE) else "coordination"
        return StyleQuestionPlan(
            question_type=StyleQuestionType.COORDINATION if domain == "coordination" else StyleQuestionType.SILHOUETTE,
            answer_path=StyleAnswerPath.KNOWLEDGE,
            requires_wardrobe=False,
            requires_rag=False,
            requires_llm=False,
            response_language=language,
            knowledge_domains=("dress_code", "style_theory"),
            topic=domain,
        )
    if inherited == StyleQuestionType.MATERIAL or (
        any(pattern.search(text) for pattern in _MATERIAL)
        and any(pattern.search(text) for pattern in _COMPAT)
    ):
        return StyleQuestionPlan(
            question_type=StyleQuestionType.MATERIAL,
            answer_path=StyleAnswerPath.KNOWLEDGE,
            requires_wardrobe=False,
            requires_rag=False,
            requires_llm=False,
            response_language=language,
            knowledge_domains=("fabric_texture",),
            topic="material",
            follow_up=follow_up,
        )
    if any(pattern.search(text) for pattern in _SILHOUETTE):
        return StyleQuestionPlan(
            question_type=StyleQuestionType.SILHOUETTE,
            answer_path=StyleAnswerPath.KNOWLEDGE,
            requires_wardrobe=False,
            requires_rag=False,
            requires_llm=False,
            response_language=language,
            knowledge_domains=("style_theory",),
            topic="silhouette",
        )
    if any(pattern.search(text) for pattern in _MATERIAL):
        return StyleQuestionPlan(
            question_type=StyleQuestionType.MATERIAL,
            answer_path=StyleAnswerPath.KNOWLEDGE,
            requires_wardrobe=False,
            requires_rag=False,
            requires_llm=False,
            response_language=language,
            knowledge_domains=("fabric_texture",),
            topic="material",
        )
    return StyleQuestionPlan(
        question_type=StyleQuestionType.REASONING,
        answer_path=StyleAnswerPath.LLM,
        requires_wardrobe=False,
        requires_rag=True,
        requires_llm=True,
        response_language=language,
        knowledge_domains=("style_theory",),
        topic="open_styling",
        follow_up=follow_up,
    )
