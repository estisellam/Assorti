"""Evaluate whether enough context exists for a shopping recommendation."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.ai.persona.expressions import clarification_for
from app.ai.recommendation.shopping_intent_patterns import (
    extract_shopping_category,
    is_general_wardrobe_shopping_request,
)
from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeContext


@dataclass(frozen=True)
class ShoppingReadinessResult:
    """Outcome of checking shopping-recommendation prerequisites."""

    is_ready: bool
    shopping_goal: str | None = None
    occasion: str | None = None
    clarification_question: str | None = None
    clarification_field: str | None = None
    missing_fields: tuple[str, ...] = ()


_VAGUE_SHOPPING_PHRASES: tuple[str, ...] = (
    "help me shop",
)

_SPECIFIC_SHOPPING_GOAL_PHRASES: tuple[str, ...] = (
    "should i buy this",
)

_OCCASION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(work|office|meeting|business|interview)\b", re.I), "work"),
    (re.compile(r"\b(wedding|ceremony)\b", re.I), "wedding"),
    (re.compile(r"\b(dinner|date night|date)\b", re.I), "dinner"),
    (re.compile(r"\b(party|celebration)\b", re.I), "party"),
    (re.compile(r"\b(vacation|travel|holiday)\b", re.I), "vacation"),
    (re.compile(r"\b(weekend|casual|everyday)\b", re.I), "casual"),
    (re.compile(r"\b(formal|gala|black tie)\b", re.I), "formal"),
)


class ShoppingReadinessEvaluator:
    """Determine if Adèle has enough context to recommend purchases confidently."""

    def evaluate(
        self,
        *,
        message: str,
        payload: MessageCreateRequest,
        wardrobe_context: WardrobeContext,
        conversation_seed: str = "",
    ) -> ShoppingReadinessResult:
        normalized = message.strip().lower()
        history = wardrobe_context.conversation_history
        seed = conversation_seed or message

        shopping_goal = self._resolve_shopping_goal(normalized, history)
        occasion = payload.requested_occasion or self._resolve_occasion(normalized, history)

        if is_general_wardrobe_shopping_request(normalized):
            return ShoppingReadinessResult(
                is_ready=True,
                shopping_goal="wardrobe_balance",
                occasion=occasion,
            )

        if self._has_specific_shopping_goal(normalized):
            return ShoppingReadinessResult(
                is_ready=True,
                shopping_goal=shopping_goal or "wardrobe_gaps",
                occasion=occasion,
            )

        if shopping_goal is not None and occasion is not None:
            return ShoppingReadinessResult(
                is_ready=True,
                shopping_goal=shopping_goal,
                occasion=occasion,
            )

        if shopping_goal is not None and not self._is_vague_shopping_request(normalized):
            return ShoppingReadinessResult(
                is_ready=True,
                shopping_goal=shopping_goal,
                occasion=occasion,
            )

        if occasion is not None and shopping_goal is None:
            return ShoppingReadinessResult(
                is_ready=False,
                occasion=occasion,
                clarification_question=clarification_for("shopping_goal", seed),
                clarification_field="shopping_goal",
                missing_fields=("shopping_goal",),
            )

        if shopping_goal is None:
            return ShoppingReadinessResult(
                is_ready=False,
                occasion=occasion,
                clarification_question=clarification_for("shopping_goal", seed),
                clarification_field="shopping_goal",
                missing_fields=("shopping_goal",),
            )

        return ShoppingReadinessResult(
            is_ready=True,
            shopping_goal=shopping_goal,
            occasion=occasion,
        )

    @staticmethod
    def _is_vague_shopping_request(message: str) -> bool:
        return any(phrase in message for phrase in _VAGUE_SHOPPING_PHRASES)

    @staticmethod
    def _has_specific_shopping_goal(message: str) -> bool:
        return any(phrase in message for phrase in _SPECIFIC_SHOPPING_GOAL_PHRASES)

    @staticmethod
    def _resolve_shopping_goal(
        message: str,
        history: list[ConversationHistoryEntry],
    ) -> str | None:
        from_message = ShoppingReadinessEvaluator._extract_category(message)
        if from_message:
            return from_message
        return ShoppingReadinessEvaluator._extract_category_from_history(history)

    @staticmethod
    def _resolve_occasion(
        message: str,
        history: list[ConversationHistoryEntry],
    ) -> str | None:
        extracted = ShoppingReadinessEvaluator._extract_from_patterns(message, _OCCASION_PATTERNS)
        if extracted:
            return extracted
        return ShoppingReadinessEvaluator._extract_from_history(history, _OCCASION_PATTERNS)

    @staticmethod
    def _extract_category(text: str) -> str | None:
        return extract_shopping_category(text)

    @staticmethod
    def _extract_category_from_history(
        history: list[ConversationHistoryEntry],
    ) -> str | None:
        for entry in reversed(history):
            if entry.role != "user":
                continue
            found = ShoppingReadinessEvaluator._extract_category(entry.content.lower())
            if found:
                return found
            if ShoppingReadinessEvaluator._is_follow_up_to_shopping_goal(entry.content):
                return entry.content.strip().lower().replace(" ", "_")[:40]
        return None

    @staticmethod
    def _is_follow_up_to_shopping_goal(content: str) -> bool:
        normalized = content.strip().lower()
        if not normalized or len(normalized.split()) > 6:
            return False
        if ShoppingReadinessEvaluator._is_vague_shopping_request(normalized):
            return False
        return True

    @staticmethod
    def _extract_from_patterns(
        text: str,
        patterns: tuple[tuple[re.Pattern[str], str], ...],
    ) -> str | None:
        for pattern, value in patterns:
            if pattern.search(text):
                return value
        return None

    @staticmethod
    def _extract_from_history(
        history: list[ConversationHistoryEntry],
        patterns: tuple[tuple[re.Pattern[str], str], ...],
    ) -> str | None:
        for entry in reversed(history):
            if entry.role != "user":
                continue
            found = ShoppingReadinessEvaluator._extract_from_patterns(
                entry.content.lower(),
                patterns,
            )
            if found:
                return found
        return None
