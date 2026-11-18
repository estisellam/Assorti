"""Conversation memory hints for Adèle's natural dialogue."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.ai.schemas.wardrobe_context import ConversationHistoryEntry

_FOLLOW_UP_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(what|which|different|another|other|instead|swap|change|replace)\b", re.I),
    re.compile(r"\b(shoes|jacket|top|bottom|blazer|coat|bag|accessory|trousers|pants)\b.*\binstead\b", re.I),
    re.compile(r"\binstead\b.*\b(shoes|jacket|top|bottom|blazer|coat|bag)\b", re.I),
)

_DISAGREEMENT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(don't like|do not like|not for me|not feeling|something else|try again|no thanks|don't love)\b", re.I),
    re.compile(r"\b(too bold|too boring|too formal|too casual|not right)\b", re.I),
)

_OUTFIT_CONTEXT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(outfit|look|wear|dressed|blazer|trousers|shoes)\b", re.I),
    re.compile(r"\b(build|create|put together)\b.*\b(outfit|look)\b", re.I),
)

_USER_PREFERENCE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(i prefer|i like|i love|i hate|i don't like|i do not like|"
        r"i usually wear|i tend to|i'm aiming for|i am aiming for)\b",
        re.I,
    ),
)


@dataclass(frozen=True)
class ConversationContext:
    """Derived conversational state from recent messages."""

    is_outfit_follow_up: bool = False
    is_disagreement: bool = False
    recent_outfit_discussed: bool = False
    editorial_hints: tuple[str, ...] = ()


class ConversationContextAnalyzer:
    """Infer follow-up intent and editorial hints from conversation history."""

    def analyze(
        self,
        *,
        message: str,
        history: list[ConversationHistoryEntry],
    ) -> ConversationContext:
        normalized = message.strip().lower()
        recent_outfit_discussed = self._recent_outfit_discussed(history)
        is_follow_up = self._is_modification_request(normalized) and recent_outfit_discussed
        is_disagreement = any(pattern.search(normalized) for pattern in _DISAGREEMENT_PATTERNS)

        hints: list[str] = []
        if is_follow_up:
            hints.append(
                "The user is refining the current outfit suggestion — not starting a new look from scratch."
            )
            hints.append(
                "Acknowledge the same outfit context briefly, then respond to the specific change."
            )
        if is_disagreement:
            hints.append(
                "The user disliked the last suggestion. Adapt warmly — do not defend the previous look."
            )
            hints.append(
                "Acknowledge briefly, then change the specific dimension they criticized — "
                "colour, formality, silhouette, or a named piece."
            )

        prior_preferences = self._recent_user_preferences(history)
        if prior_preferences:
            hints.append(
                "When it genuinely improves advice, reference earlier conversation naturally — "
                "e.g. 'Earlier you mentioned...' or 'Since we're building on your previous outfit...'."
            )
            hints.append(
                "Prior user notes (mention only when relevant): "
                + "; ".join(prior_preferences[:3])
            )

        return ConversationContext(
            is_outfit_follow_up=is_follow_up,
            is_disagreement=is_disagreement,
            recent_outfit_discussed=recent_outfit_discussed,
            editorial_hints=tuple(hints),
        )

    @staticmethod
    def _is_modification_request(message: str) -> bool:
        return any(pattern.search(message) for pattern in _FOLLOW_UP_PATTERNS)

    @staticmethod
    def _recent_outfit_discussed(history: list[ConversationHistoryEntry]) -> bool:
        recent = history[-6:]
        for entry in reversed(recent):
            if entry.outfit_generated:
                return True
            if any(pattern.search(entry.content.lower()) for pattern in _OUTFIT_CONTEXT_PATTERNS):
                return True
        return False

    @staticmethod
    def _recent_user_preferences(history: list[ConversationHistoryEntry]) -> list[str]:
        preferences: list[str] = []
        for entry in history[-8:]:
            if entry.role != "user":
                continue
            normalized = entry.content.strip()
            if not normalized or len(normalized.split()) > 24:
                continue
            if any(pattern.search(normalized) for pattern in _USER_PREFERENCE_PATTERNS):
                preferences.append(normalized)
        return preferences[-3:]
