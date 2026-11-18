"""Client-side graceful error sanitization for Adèle."""

from __future__ import annotations

import hashlib
import re
from typing import Literal

FailureKind = Literal["timeout", "timeout_exhausted", "connection", "response", "generic"]

GRACEFUL_TIMEOUT_MESSAGES: tuple[str, ...] = (
    "I'm still working on your look 🤍\n\n"
    "This is taking a little longer than usual, but I'm still with your request.",
    "I'm putting your look together now 🤍\n\n"
    "Please stay with me for a moment while I finish.",
    "I'm still curating your outfit 🤍\n\n"
    "I'll bring it here as soon as it's ready.",
)

GRACEFUL_TIMEOUT_RECOVERY_EXHAUSTED_MESSAGES: tuple[str, ...] = (
    "I'm so sorry 🤍\n\n"
    "Your styling request took longer than expected and I wasn't able to finish in time.\n\n"
    "Please wait a moment, then open this conversation again to see whether your look arrived.",
    "I'm sorry 🤍\n\n"
    "I needed more time than I had for that request.\n\n"
    "If you stay on this conversation, I'll show your look here the moment it completes.",
)

GRACEFUL_CONNECTION_MESSAGES: tuple[str, ...] = (
    "I'm sorry 🤍\n\nI'm not quite with you at the moment.\n\n"
    "Please try again in a little while.",
    "I'm so sorry 🤍\n\nSomething kept me from finishing just now.\n\n"
    "Could you send that again when you have a moment?",
    "I'm sorry.\n\nI wasn't able to stay with your request just now. 🤍\n\n"
    "Please try again in a moment.",
)

GRACEFUL_RESPONSE_MESSAGES: tuple[str, ...] = (
    "I'm sorry 🤍\n\nI wasn't able to finish that request just now.\n\n"
    "Please try again in a moment.",
    "I'm so sorry.\n\nI lost my train of thought for a second. 🤍\n\n"
    "Would you mind sending that again?",
    "I'm sorry 🤍\n\nThat didn't land the way I intended.\n\n"
    "Could you try once more?",
)

GRACEFUL_GENERIC_MESSAGES: tuple[str, ...] = (
    "I'm so sorry 🤍\n\nSomething interrupted me for a moment.\n\n"
    "Could you try sending that again in a little while?",
    "I'm sorry 🤍\n\nI wasn't able to finish that request just now.\n\n"
    "Please try again in a moment.",
    "I'm so sorry.\n\nI lost my train of thought for a second. 🤍\n\n"
    "Would you mind sending that again?",
    "I'm sorry 🤍\n\nSomething interrupted me while I was working on your styling request.\n\n"
    "Could you try again in a little while?",
)

_PHRASES_BY_KIND: dict[FailureKind, tuple[str, ...]] = {
    "timeout": GRACEFUL_TIMEOUT_MESSAGES,
    "timeout_exhausted": GRACEFUL_TIMEOUT_RECOVERY_EXHAUSTED_MESSAGES,
    "connection": GRACEFUL_CONNECTION_MESSAGES,
    "response": GRACEFUL_RESPONSE_MESSAGES,
    "generic": GRACEFUL_GENERIC_MESSAGES,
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

__all__ = [
    "classify_message_from_text",
    "graceful_error_message_from_text",
    "is_technical_error_message",
    "is_timeout_error_message",
    "recovery_waiting_message",
    "to_friendly_stylist_error",
]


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


def is_timeout_error_message(message: str) -> bool:
    """Return True when a technical error indicates an HTTP read timeout."""
    return classify_message_from_text(message) == "timeout"


def recovery_waiting_message(*, seed: str) -> str:
    """Return copy shown while waiting for a timed-out backend response."""
    return _pick_for_kind(kind="timeout", seed=seed)


def recovery_exhausted_message(*, seed: str) -> str:
    """Return copy shown when automatic recovery polling gives up."""
    return _pick_for_kind(kind="timeout_exhausted", seed=seed)


def graceful_error_message_from_text(*, seed: str, message: str) -> str:
    """Return an in-character recovery message for a technical error string."""
    if not is_technical_error_message(message):
        return message.strip()
    kind = classify_message_from_text(message)
    return _pick_for_kind(kind=kind, seed=seed)


def is_technical_error_message(message: str) -> bool:
    """Return True when a message looks like a raw technical error."""
    normalized = message.strip()
    if not normalized:
        return True
    return bool(_TECHNICAL_MESSAGE_PATTERN.search(normalized))


def to_friendly_stylist_error(message: str, *, seed: str = "stylist") -> str:
    """Return Adèle's in-character message for a failed stylist request."""
    return graceful_error_message_from_text(seed=seed, message=message)


def _pick_for_kind(*, kind: FailureKind, seed: str) -> str:
    phrases = _PHRASES_BY_KIND[kind]
    return _pick_phrase(phrases, seed=f"graceful:{kind}:{seed}")


def _pick_phrase(phrases: tuple[str, ...], seed: str) -> str:
    """Deterministically rotate phrases without repeating every turn."""
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    index = int(digest[:8], 16) % len(phrases)
    return phrases[index]
