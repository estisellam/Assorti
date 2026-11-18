"""In-character graceful error messages for Adèle."""

from __future__ import annotations

import json
import re
from typing import Literal

from app.ai.gateway.exceptions import LLMConnectionError, LLMGatewayError, LLMResponseError, LLMTimeoutError
from app.ai.persona.expressions import pick_phrase
from app.ai.persona.graceful_failure_phrases import (
    ALL_GRACEFUL_FAILURE_PHRASES,
    GRACEFUL_FAILURE_PHRASES,
    GRACEFUL_OUTFIT_FAILURE_PHRASES,
    GRACEFUL_OUTFIT_FAILURE_PRODUCT_EN,
    GRACEFUL_OUTFIT_FAILURE_PRODUCT_HE,
)
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry
from app.core.exceptions import AIResponseValidationError, InvalidAIResponseError

FailureKind = Literal["timeout", "connection", "response", "generic"]

GRACEFUL_TIMEOUT_MESSAGES: tuple[str, ...] = GRACEFUL_FAILURE_PHRASES
GRACEFUL_CONNECTION_MESSAGES: tuple[str, ...] = GRACEFUL_FAILURE_PHRASES
GRACEFUL_RESPONSE_MESSAGES: tuple[str, ...] = GRACEFUL_FAILURE_PHRASES
GRACEFUL_GENERIC_MESSAGES: tuple[str, ...] = GRACEFUL_FAILURE_PHRASES
GRACEFUL_OUTFIT_FAILURE_MESSAGES: tuple[str, ...] = (
    *GRACEFUL_FAILURE_PHRASES,
    *GRACEFUL_OUTFIT_FAILURE_PHRASES,
)

_GRACEFUL_OUTFIT_FAILURE_BY_KIND: dict[FailureKind, tuple[str, ...]] = {
    "timeout": GRACEFUL_OUTFIT_FAILURE_MESSAGES,
    "connection": GRACEFUL_OUTFIT_FAILURE_MESSAGES,
    "response": GRACEFUL_OUTFIT_FAILURE_MESSAGES,
    "generic": GRACEFUL_OUTFIT_FAILURE_MESSAGES,
}

_PHRASES_BY_KIND: dict[FailureKind, tuple[str, ...]] = {
    "timeout": GRACEFUL_FAILURE_PHRASES,
    "connection": GRACEFUL_FAILURE_PHRASES,
    "response": GRACEFUL_FAILURE_PHRASES,
    "generic": GRACEFUL_FAILURE_PHRASES,
}

_TECHNICAL_MESSAGE_PATTERN = re.compile(
    r"""
    timeout|
    timed\s*out|
    connection\s*error|
    ollama|
    http\s*\d{3}|
    \b500\b|\b502\b|\b503\b|\b504\b|
    invalid\s*json|
    jsondecode|
    stack\s*trace|
    traceback|
    exception|
    internal\s*server|
    backend|
    llm_|
    invalid_ai_response|
    ai_response_validation|
    request\s*failed|
    unexpected\s*response|
    could\s*not\s*connect|
    language\s*model|
    network\s*error|
    parse\s*error|
    parsing\s*error|
    service\s*unavailable
    """,
    re.I | re.X,
)


def classify_ai_failure(exc: BaseException) -> FailureKind:
    """Map an exception to a user-safe failure category."""
    if isinstance(exc, LLMTimeoutError):
        return "timeout"
    if isinstance(exc, LLMConnectionError):
        return "connection"
    if isinstance(
        exc,
        (
            InvalidAIResponseError,
            AIResponseValidationError,
            LLMResponseError,
            json.JSONDecodeError,
        ),
    ):
        return "response"
    if isinstance(exc, LLMGatewayError):
        return "connection"
    return "generic"


def classify_message_from_text(message: str) -> FailureKind:
    """Infer a failure category from a technical client or API error string."""
    normalized = message.lower()
    if "timeout" in normalized or "timed out" in normalized:
        return "timeout"
    if any(
        token in normalized
        for token in (
            "connect",
            "unavailable",
            "backend",
            "language model",
            "ollama",
            "network",
            "service unavailable",
        )
    ):
        return "connection"
    if any(
        token in normalized
        for token in (
            "json",
            "validation",
            "parse",
            "invalid response",
        )
    ):
        return "response"
    return "generic"


def collect_used_graceful_phrases(
    history: list[ConversationHistoryEntry],
) -> tuple[str, ...]:
    """Return graceful failure phrases already shown in this conversation."""
    known = set(ALL_GRACEFUL_FAILURE_PHRASES)
    used: list[str] = []
    for entry in history:
        if entry.role != "assistant":
            continue
        content = entry.content.strip()
        if content in known:
            used.append(content)
    return tuple(used)


def graceful_error_message(
    *,
    seed: str,
    exc: BaseException | None = None,
    exclude: tuple[str, ...] = (),
) -> str:
    """Return a warm in-character message for a failed Adèle request."""
    kind = classify_ai_failure(exc) if exc is not None else "generic"
    return _pick_for_kind(kind=kind, seed=seed, exclude=exclude)


def graceful_outfit_failure_message(
    *,
    seed: str,
    exc: BaseException | None = None,
    exclude: tuple[str, ...] = (),
    locale: str | None = None,
) -> str:
    """Return an outfit-specific recovery message after generation fails."""
    language = (locale or "").split("-")[0].lower()
    if language == "he":
        return GRACEFUL_OUTFIT_FAILURE_PRODUCT_HE
    if language == "en":
        return GRACEFUL_OUTFIT_FAILURE_PRODUCT_EN
    kind = classify_ai_failure(exc) if exc is not None else "generic"
    phrases = _GRACEFUL_OUTFIT_FAILURE_BY_KIND[kind]
    return _pick_graceful_phrase(
        phrases,
        seed=f"graceful:outfit:{kind}:{seed}",
        exclude=exclude,
    )


def graceful_error_message_from_text(
    *,
    seed: str,
    message: str,
    exclude: tuple[str, ...] = (),
) -> str:
    """Return an in-character recovery message for a technical error string."""
    if not is_technical_error_message(message):
        return message.strip()
    kind = classify_message_from_text(message)
    return _pick_for_kind(kind=kind, seed=seed, exclude=exclude)


def is_technical_error_message(message: str) -> bool:
    """Return True when a message looks like a raw technical error."""
    normalized = message.strip()
    if not normalized:
        return True
    return bool(_TECHNICAL_MESSAGE_PATTERN.search(normalized))


def _pick_for_kind(
    *,
    kind: FailureKind,
    seed: str,
    exclude: tuple[str, ...] = (),
) -> str:
    phrases = _PHRASES_BY_KIND[kind]
    return _pick_graceful_phrase(phrases, seed=f"graceful:{kind}:{seed}", exclude=exclude)


def _pick_graceful_phrase(
    phrases: tuple[str, ...],
    *,
    seed: str,
    exclude: tuple[str, ...] = (),
) -> str:
    available = [phrase for phrase in phrases if phrase not in exclude]
    if not available:
        available = list(phrases)
    return pick_phrase(tuple(available), seed=f"{seed}:{len(exclude)}")
