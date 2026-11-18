"""Adèle persona definitions."""

from app.ai.persona.adele_laurent import (
    ADELE_LAURENT_PERSONA,
    FRENCH_EXPRESSIONS,
    MAX_FRENCH_EXPRESSIONS_PER_RESPONSE,
    MAX_PERSONAL_MESSAGE_WORDS,
)
from app.ai.persona.identity_knowledge import (
    IDENTITY_ANSWERS,
    is_personal_question,
    resolve_personal_question,
)

__all__ = [
    "ADELE_LAURENT_PERSONA",
    "FRENCH_EXPRESSIONS",
    "IDENTITY_ANSWERS",
    "MAX_FRENCH_EXPRESSIONS_PER_RESPONSE",
    "MAX_PERSONAL_MESSAGE_WORDS",
    "is_personal_question",
    "resolve_personal_question",
]
