"""Central response-language resolution for Adèle.

Policy:
A. Explicit app language is the source of truth when provided.
B. Otherwise infer from the current user message only.
C. History, wardrobe names, profile copy, prompts, and device locale never
   decide the reply language.
D. Conversation language is only a fallback when app language is unavailable.
"""

from __future__ import annotations

from dataclasses import dataclass
import re

_HEBREW = re.compile(r"[\u0590-\u05F2]")  # exclude geresh/gershayim (U+05F3/U+05F4) used in English punctuation
_LATIN = re.compile(r"[A-Za-z]")


@dataclass(frozen=True)
class LanguageResolution:
    ui_locale: str | None
    detected_message_language: str | None
    conversation_language: str | None
    resolved_response_language: str
    composer_language: str

    def as_dict(self) -> dict[str, str | None]:
        return {
            "ui_locale": self.ui_locale,
            "detected_message_language": self.detected_message_language,
            "conversation_language": self.conversation_language,
            "resolved_response_language": self.resolved_response_language,
            "composer_language": self.composer_language,
        }


def normalize_locale(value: str | None) -> str | None:
    token = (value or "").strip().lower().replace("_", "-")
    if not token:
        return None
    short = token.split("-")[0]
    if short in {"he", "en"}:
        return short
    return None


def detect_message_language(content: str) -> str | None:
    """Language of this turn only. Wardrobe/item names are not an input."""
    hebrew = len(_HEBREW.findall(content or ""))
    latin = len(_LATIN.findall(content or ""))
    if hebrew == 0 and latin == 0:
        return None
    if hebrew and not latin:
        return "he"
    if latin and not hebrew:
        return "en"
    if hebrew >= latin * 2:
        return "he"
    if latin >= hebrew * 2:
        return "en"
    return "he" if hebrew > latin else "en"


def resolve_response_language(
    *,
    content: str,
    ui_locale: str | None = None,
    conversation_language: str | None = None,
) -> LanguageResolution:
    """Resolve the reply language for one user send."""
    detected = detect_message_language(content)
    ui = normalize_locale(ui_locale)
    conversation = normalize_locale(conversation_language) or ui
    if ui:
        resolved = ui
    elif conversation:
        resolved = conversation
    elif detected:
        resolved = detected
    else:
        resolved = "he"
    return LanguageResolution(
        ui_locale=ui,
        detected_message_language=detected,
        conversation_language=conversation,
        resolved_response_language=resolved,
        composer_language=resolved,
    )


def language_mismatch(text: str, expected: str | None) -> bool:
    """True when the assistant body is overwhelmingly the wrong script."""
    expected_lang = normalize_locale(expected)
    if not expected_lang or not (text or "").strip():
        return False
    hebrew = len(_HEBREW.findall(text))
    latin = len(_LATIN.findall(text))
    letters = hebrew + latin
    if letters < 8:
        return False
    if expected_lang == "en":
        return hebrew / letters >= 0.45
    if expected_lang == "he":
        return latin / letters >= 0.7
    return False
