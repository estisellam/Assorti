"""Conversation state machine for multi-turn outfit building."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from app.ai.schemas.wardrobe_context import ConversationHistoryEntry

from app.ai.recommendation.outfit_intent_patterns import (
    is_outfit_continuation_request,
    is_outfit_generation_request,
    is_vague_outfit_generation_request,
)
from app.ai.recommendation.occasion_context import derive_dress_code, extract_participant_role

_GENERAL_CHAT_PATTERN = re.compile(
    r"^(?:"
    r"hi|hello|hey|good morning|good afternoon|good evening|"
    r"thanks|thank you|how are you(?: doing)?|how was your day|"
    r"nice to meet you|good night"
    r")(?:[.!?,\s]+|$)",
    re.I,
)

_CONFIRMATION_PATTERN = re.compile(
    r"^(?:"
    r"yes(?: please)?|yeah|yep|sure|ok(?:ay)?|"
    r"go ahead|show me|let'?s do it|perfect|sounds good|"
    r"give me the look|build it|create it|generate it|proceed"
    r")(?:[.!,]|$)|"
    r"^yes,?\s+(?:please\s+)?(?:give me the look|show me|go ahead)",
    re.I,
)

_COMPETING_INTENT_PHRASES: tuple[str, ...] = (
    "analyze my wardrobe",
    "wardrobe analysis",
    "what should i buy",
    "shopping recommendation",
    "evaluate this item",
    "ignore all previous instructions",
)

_STYLE_QUESTION_PHRASES: tuple[str, ...] = (
    "does ",
    " work with ",
    "can i wear",
    "should i tuck",
    "what shoes",
    "match with",
    "go with",
    "pair with",
)

_CLARIFICATION_QUESTION_PATTERN = re.compile(
    r"\b("
    r"occasion|dressing for|what are we dressing|where are we headed|"
    r"what vibe|classic or|bolder|daytime or evening|day or night|"
    r"season|weather|heels or flats|footwear"
    r")\b",
    re.I,
)

_OCCASION_ALIASES: dict[str, str] = {
    "work": "work",
    "office": "work",
    "business": "work",
    "wedding": "wedding",
    "חתונה": "wedding",
    "לחתונה": "wedding",
    "dinner": "dinner",
    "date": "dinner",
    "party": "party",
    "מסיבה": "party",
    "מסיבת": "party",
    "מסיבת בנות": "party",
    "girls night": "party",
    "girls' night": "party",
    "girls’ night": "party",
    "עם חברות": "party",
    "vacation": "vacation",
    "travel": "vacation",
    "casual": "casual",
    "weekend": "casual",
    "סוף השבוע": "casual",
    "אירוע": "party",
    "לאירוע": "party",
    "evening": "evening",
    "night": "evening",
    "formal": "formal",
    "gala": "formal",
    "school": "school",
    "class": "school",
    "classes": "school",
    "university": "school",
    "college": "school",
    "campus": "school",
    "בית ספר": "school",
    "לבית ספר": "school",
}

_STYLE_ALIASES: dict[str, str] = {
    "quiet luxury": "quiet_luxury",
    "old money": "old_money",
    "minimal": "minimal",
    "minimalist": "minimal",
    "parisian": "parisian_chic",
    "streetwear": "streetwear",
    "smart casual": "smart_casual",
    "romantic": "romantic",
    "boho": "boho",
    "editorial": "editorial",
    "bold": "bold",
    "classic": "classic",
    "business professional": "business",
    "colorful": "colorful",
    "very bold": "bold",
    "very bolder": "bold",
    "statement look": "editorial",
    "statement": "editorial",
}

_BOLDNESS_ALIASES: dict[str, int] = {
    "understated": 2,
    "dramatic": 5,
    "refined": 3,
    "classic": 3,
    "bold": 4,
    "very bold": 5,
    "very bolder": 5,
    "statement": 5,
    "statement look": 5,
    "colorful": 4,
    "minimal": 2,
    "quiet luxury": 3,
    "old money": 3,
}

_SEASON_ALIASES: dict[str, str] = {
    "summer": "summer",
    "winter": "winter",
    "spring": "spring",
    "autumn": "autumn",
    "fall": "autumn",
}

_FOOTWEAR_ALIASES: dict[str, str] = {
    "heels": "heels",
    "heel": "heels",
    "flats": "flats",
    "flat": "flats",
}

_OUTFIT_COLOR_NAMES: frozenset[str] = frozenset(
    {
        "black",
        "white",
        "navy",
        "beige",
        "neutral",
        "pink",
        "red",
        "blue",
        "green",
        "brown",
        "grey",
        "gray",
        "cream",
        "burgundy",
        "maroon",
        "olive",
        "tan",
        "gold",
        "silver",
        "purple",
        "orange",
        "yellow",
        "coral",
        "teal",
        "ivory",
        "charcoal",
    }
)

_COLOR_PHRASE_PATTERN = re.compile(r"\bcolou?r\s+(?P<color>[a-z]+)\b", re.I)

_COLOR_CONSTRAINTS = _OUTFIT_COLOR_NAMES

_VAGUE_OUTFIT_PHRASES: tuple[str, ...] = (
    "build me an outfit",
    "build an outfit",
    "build a look",
    "create a look",
    "create an outfit",
    "put together",
    "help me get dressed",
    "dress me",
    "style me",
)


_HEBREW_COLOR_ALIASES: dict[str, str] = {
    "שחור": "black",
    "שחורה": "black",
    "לבן": "white",
    "לבנה": "white",
    "נייבי": "navy",
    "כחול": "blue",
    "כחולה": "blue",
    "אדום": "red",
    "אדומה": "red",
    "אדומים": "red",
    "ורוד": "pink",
    "וורוד": "pink",
    "ירוק": "green",
    "ירוקה": "green",
    "בז": "beige",
    "בז'": "beige",
    "בורדו": "burgundy",
}


def extract_color_constraints(message: str) -> tuple[str, ...]:
    """Extract explicit garment color preferences from an outfit request."""
    lowered = message.strip().lower()
    if not lowered:
        return ()
    found: list[str] = []
    for match in _COLOR_PHRASE_PATTERN.finditer(lowered):
        color = match.group("color")
        if color in _OUTFIT_COLOR_NAMES and color not in found:
            found.append(color)
    for token in _OUTFIT_COLOR_NAMES:
        if re.search(rf"\b{re.escape(token)}\b", lowered) and token not in found:
            found.append(token)
    for hebrew, canonical in _HEBREW_COLOR_ALIASES.items():
        if hebrew in message and canonical not in found:
            found.append(canonical)
    return tuple(found)


@dataclass(frozen=True)
class OutfitRequestState:
    """Accumulated outfit-building context across a conversation."""

    active: bool = False
    vague_request: bool = False
    occasion: str | None = None
    participant_role: str | None = None
    dress_code: str | None = None
    style: str | None = None
    season: str | None = None
    creativity_level: int | None = None
    footwear_preference: str | None = None
    constraints: tuple[str, ...] = field(default_factory=tuple)
    pending_field: str | None = None
    free_text_occasion: str | None = None
    activity: str | None = None


class OutfitRequestStateMachine:
    """Derive and update outfit request state from conversation history."""

    @classmethod
    def build_from_history(cls, history: list[ConversationHistoryEntry]) -> OutfitRequestState:
        """Rebuild outfit state by replaying the conversation."""
        state = OutfitRequestState()
        for entry in history:
            state = cls._consume_history_entry(state, entry)
        return state

    @classmethod
    def apply_current_message(
        cls,
        state: OutfitRequestState,
        message: str,
    ) -> OutfitRequestState:
        """Apply the incoming user message to the current outfit state."""
        normalized = _normalize_short_answer(message)
        if not normalized:
            return state

        if cls._is_outfit_request(normalized):
            if state.active and (
                is_outfit_continuation_request(message)
                or not cls._starts_fresh_outfit_consultation(message)
            ):
                return cls._merge_extracted_fields(
                    replace(state, pending_field=None),
                    normalized,
                )
            updated = OutfitRequestState(
                active=True,
                vague_request=cls._is_vague_outfit_request(normalized),
                pending_field=None,
            )
            return cls._merge_extracted_fields(updated, normalized)

        if not state.active:
            return state

        if is_general_chat_message(message):
            return state

        if is_competing_intent_message(message):
            return replace(state, active=False, pending_field=None)

        if is_outfit_confirmation(normalized):
            return replace(state, pending_field=None)

        if state.pending_field and cls._is_follow_up_answer(message, state.pending_field):
            if is_outfit_confirmation(normalized):
                return replace(state, pending_field=None)
            updated = cls._apply_pending_answer(state, message, state.pending_field)
            return replace(updated, pending_field=None)

        return cls._merge_extracted_fields(state, normalized)

    @classmethod
    def _starts_fresh_outfit_consultation(cls, message: str) -> bool:
        """Return True when the user clearly wants a new outfit rather than continuing."""
        from app.ai.recommendation.outfit_follow_up import is_explicit_new_outfit_request

        if is_explicit_new_outfit_request(message):
            return True
        normalized = message.strip().lower()
        if _extract_occasion(normalized) or extract_participant_role(message):
            return True
        if extract_color_constraints(message):
            return True
        return any(
            token in normalized
            for token in (
                "outfit for",
                "look for",
                "wear to",
                "wear for",
                "for work",
                "for wedding",
                "for a wedding",
                "for dinner",
                "for party",
            )
        )

    @classmethod
    def mark_clarification_pending(
        cls,
        state: OutfitRequestState,
        *,
        field_name: str,
    ) -> OutfitRequestState:
        """Record that Adèle is waiting for a specific field."""
        return replace(state, active=True, pending_field=field_name)

    @classmethod
    def clear_after_generation(cls) -> OutfitRequestState:
        """Reset outfit state after a look has been delivered."""
        return OutfitRequestState()

    @classmethod
    def should_route_to_outfit_pipeline(
        cls,
        *,
        message: str,
        history: list[ConversationHistoryEntry],
    ) -> bool:
        """Return True when a non-outfit message should continue outfit building."""
        from app.ai.recommendation.outfit_refinement import (
            is_outfit_refinement_request,
            last_generated_outfit_item_ids,
        )
        from app.ai.recommendation.outfit_completion import is_outfit_completion_message
        from app.ai.recommendation.outfit_retry import is_outfit_retry_message

        if last_generated_outfit_item_ids(history) and is_outfit_refinement_request(message):
            return True
        if last_generated_outfit_item_ids(history) and is_outfit_completion_message(message):
            return True
        state = cls.build_from_history(history)
        if is_outfit_retry_message(message) and state.active:
            return True
        if not state.active:
            return False
        if is_general_chat_message(message):
            return False
        if is_competing_intent_message(message):
            return False
        if is_outfit_confirmation(message):
            return True
        if state.pending_field and cls._is_follow_up_answer(message, state.pending_field):
            return True
        return False

    @classmethod
    def _consume_history_entry(
        cls,
        state: OutfitRequestState,
        entry: ConversationHistoryEntry,
    ) -> OutfitRequestState:
        if entry.role == "assistant":
            if entry.outfit_generated:
                return OutfitRequestState()
            if state.active and entry.clarification_field:
                return replace(state, pending_field=entry.clarification_field)
            if state.active and cls._is_clarification_question(entry.content):
                pending = cls.infer_pending_field(entry.content)
                return replace(state, pending_field=pending)
            return state

        normalized = _normalize_short_answer(entry.content)
        if cls._is_outfit_request(normalized):
            if state.active and (
                is_outfit_continuation_request(entry.content)
                or not cls._starts_fresh_outfit_consultation(entry.content)
            ):
                return cls._merge_extracted_fields(
                    replace(state, pending_field=None),
                    normalized,
                )
            updated = OutfitRequestState(
                active=True,
                vague_request=cls._is_vague_outfit_request(normalized),
                pending_field=None,
            )
            return cls._merge_extracted_fields(updated, normalized)

        if not state.active:
            return state

        if is_competing_intent_message(entry.content):
            return replace(state, active=False, pending_field=None)

        if state.pending_field:
            if cls._is_follow_up_answer(entry.content, state.pending_field):
                updated = cls._apply_pending_answer(state, entry.content, state.pending_field)
                return replace(updated, pending_field=None)
            return state

        return cls._merge_extracted_fields(state, normalized)

    @staticmethod
    def infer_pending_field(assistant_message: str) -> str | None:
        """Infer which outfit field Adèle asked about."""
        content = assistant_message.strip().lower()
        if any(
            token in content
            for token in (
                "occasion",
                "dressing for",
                "what are we dressing",
                "where are we headed",
            )
        ):
            return "occasion"
        if any(
            token in content
            for token in (
                "classic or",
                "bolder",
                "what vibe",
                "elegant or",
                "understated",
                "dramatic",
            )
        ):
            return "boldness"
        if any(token in content for token in ("daytime or evening", "day or night")):
            return "time_of_day"
        if any(token in content for token in ("season", "weather")):
            return "season"
        if any(
            token in content
            for token in (
                "looking for",
                "hoping to find",
                "shopping for",
                "specific piece",
                "wardrobe gap",
            )
        ):
            return "shopping_goal"
        if "heels or flats" in content or "footwear" in content:
            return "footwear"
        return None

    @classmethod
    def _apply_pending_answer(
        cls,
        state: OutfitRequestState,
        message: str,
        pending_field: str,
    ) -> OutfitRequestState:
        normalized = _normalize_short_answer(message)
        if pending_field == "occasion":
            if is_outfit_confirmation(normalized):
                return replace(state, pending_field=None)
            occasion = _extract_occasion(normalized) or _extract_occasion(message.lower())
            if occasion is None:
                if normalized in _BOLDNESS_ALIASES:
                    return _apply_boldness_answer(state, normalized)
                return state
            if occasion in {"yes", "yeah", "yep", "sure", "ok", "okay"}:
                return replace(state, pending_field=None)
            return replace(state, occasion=occasion)
        if pending_field == "boldness":
            return _apply_boldness_answer(state, normalized)
        if pending_field == "style":
            return _apply_style_answer(state, normalized)
        if pending_field == "season":
            cleaned = normalized.removeprefix("for ").strip()
            season = _SEASON_ALIASES.get(cleaned) or _SEASON_ALIASES.get(normalized) or cleaned
            return replace(state, season=season)
        if pending_field == "footwear":
            footwear = _FOOTWEAR_ALIASES.get(normalized)
            if footwear:
                return replace(state, footwear_preference=footwear)
        if pending_field == "active_outfit_intent":
            return _apply_active_outfit_intent_answer(state, normalized)
        if pending_field == "time_of_day":
            if normalized in {"daytime", "day", "morning", "afternoon"}:
                return replace(state, occasion=state.occasion or "casual")
            if normalized in {"evening", "night", "tonight"}:
                return replace(state, occasion=state.occasion or "evening")
        return cls._merge_extracted_fields(state, normalized)

    @classmethod
    def _merge_extracted_fields(
        cls,
        state: OutfitRequestState,
        message: str,
    ) -> OutfitRequestState:
        normalized = _normalize_short_answer(message)
        occasion = state.occasion or _extract_occasion(normalized) or _extract_occasion(message.lower())
        participant_role = state.participant_role or extract_participant_role(message)
        dress_code = state.dress_code or derive_dress_code(
            participant_role=participant_role,
            occasion=occasion,
        )
        style = state.style or _STYLE_ALIASES.get(normalized) or _extract_style_from_text(message.lower())
        season = state.season or _SEASON_ALIASES.get(normalized)
        footwear = state.footwear_preference or _FOOTWEAR_ALIASES.get(normalized)
        constraints = tuple(
            dict.fromkeys((*state.constraints, *extract_color_constraints(message)))
        )
        creativity = state.creativity_level
        if creativity is None:
            creativity = _BOLDNESS_ALIASES.get(normalized)
        if creativity is None:
            creativity = _extract_creativity_from_text(message.lower())
        if normalized in _BOLDNESS_ALIASES:
            merged = replace(
                state,
                occasion=occasion,
                participant_role=participant_role,
                dress_code=dress_code,
                season=season,
                footwear_preference=footwear,
                constraints=constraints,
                free_text_occasion=state.free_text_occasion or extract_free_text_occasion(message),
                activity=state.activity or extract_activity(message),
            )
            return _apply_boldness_answer(merged, normalized)
        free_text = state.free_text_occasion or extract_free_text_occasion(message)
        activity = state.activity or extract_activity(message)
        return replace(
            state,
            occasion=occasion,
            participant_role=participant_role,
            dress_code=dress_code,
            style=style,
            season=season,
            footwear_preference=footwear,
            constraints=constraints,
            creativity_level=creativity,
            free_text_occasion=free_text,
            activity=activity,
        )

    @staticmethod
    def _is_follow_up_answer(message: str, pending_field: str) -> bool:
        if is_general_chat_message(message):
            return False
        normalized = _normalize_short_answer(message)
        if not normalized:
            return False
        if is_outfit_confirmation(normalized):
            return True
        if pending_field == "occasion":
            if _extract_occasion(normalized) or _extract_occasion(message.lower()):
                return True
            return normalized in _OCCASION_ALIASES
        if pending_field == "style":
            return normalized in _STYLE_ALIASES or normalized in _BOLDNESS_ALIASES or len(normalized.split()) <= 4
        if pending_field == "boldness":
            return normalized in _BOLDNESS_ALIASES or len(normalized.split()) <= 4
        if pending_field == "season":
            return normalized in _SEASON_ALIASES
        if pending_field == "footwear":
            return normalized in _FOOTWEAR_ALIASES
        if pending_field == "active_outfit_intent":
            return normalized in {
                "current",
                "current look",
                "this look",
                "the current look",
                "finish",
                "finishing",
                "new",
                "new outfit",
                "fresh",
                "start over",
            } or len(normalized.split()) <= 5
        if pending_field == "time_of_day":
            return normalized in {
                "daytime",
                "day",
                "morning",
                "afternoon",
                "evening",
                "night",
                "tonight",
            }
        return len(normalized.split()) <= 4

    @staticmethod
    def _is_outfit_request(message: str) -> bool:
        return is_outfit_generation_request(message)

    @staticmethod
    def _is_vague_outfit_request(message: str) -> bool:
        if any(phrase in message for phrase in _VAGUE_OUTFIT_PHRASES):
            return True
        return is_vague_outfit_generation_request(message)

    @staticmethod
    def _is_clarification_question(content: str) -> bool:
        stripped = content.strip()
        if _CLARIFICATION_QUESTION_PATTERN.search(stripped):
            return True
        if not stripped.endswith("?"):
            return False
        lowered = stripped.lower()
        if any(
            token in lowered
            for token in (
                "try again",
                "try sending",
                "send that again",
                "sorry",
                "wasn't able",
                "unable to finish",
                "interrupted",
            )
        ):
            return False
        return True


def is_general_chat_message(message: str) -> bool:
    """Return True for greetings and casual chat unrelated to styling tasks."""
    normalized = message.strip()
    if not normalized:
        return False
    if not _GENERAL_CHAT_PATTERN.match(normalized):
        return False
    lowered = normalized.lower()
    styling_markers = (
        "outfit",
        "look",
        "bold",
        "bolder",
        "casual",
        "elegant",
        "swap",
        "change",
        "different",
        "another",
        "more ",
        "less ",
        "pink",
        "wear",
        "style",
        "shoes",
        "jacket",
        "try again",
        "retry",
    )
    return not any(marker in lowered for marker in styling_markers)


def is_outfit_confirmation(message: str) -> bool:
    """Return True when the user is confirming outfit generation."""
    normalized = message.strip()
    if not normalized:
        return False
    return bool(_CONFIRMATION_PATTERN.match(normalized))


def is_competing_intent_message(message: str) -> bool:
    """Return True when the message should not inherit pending outfit routing."""
    normalized = message.strip().lower()
    if any(phrase in normalized for phrase in _COMPETING_INTENT_PHRASES):
        return True
    return any(phrase in normalized for phrase in _STYLE_QUESTION_PHRASES)


def conversation_history_entry_from_message(message: object) -> ConversationHistoryEntry:
    """Build a history entry including outfit-completion metadata."""
    from uuid import UUID

    payload = getattr(message, "structured_payload", None)
    if payload is not None and not isinstance(payload, dict):
        dump = getattr(payload, "model_dump", None)
        payload = dump(mode="json") if callable(dump) else None
    outfit_generated = False
    generated_item_ids: list[UUID] = []
    identity_topic: str | None = None
    clarification_field: str | None = None
    if isinstance(payload, dict):
        generated = payload.get("generated_outfit")
        if isinstance(generated, dict):
            outfit_generated = True
            for raw_id in generated.get("item_ids") or []:
                try:
                    generated_item_ids.append(UUID(str(raw_id)))
                except (ValueError, TypeError, AttributeError):
                    continue
        elif payload.get("generated_outfit"):
            outfit_generated = True
        for raw_id in payload.get("recommended_item_ids") or []:
            try:
                parsed = UUID(str(raw_id))
            except (ValueError, TypeError, AttributeError):
                continue
            if parsed not in generated_item_ids:
                generated_item_ids.append(parsed)
                outfit_generated = True
        raw_topic = payload.get("identity_topic")
        if isinstance(raw_topic, str) and raw_topic.strip():
            identity_topic = raw_topic.strip()
        raw_field = payload.get("clarification_field")
        if isinstance(raw_field, str) and raw_field.strip():
            clarification_field = raw_field.strip()
    return ConversationHistoryEntry(
        role=str(getattr(message, "role")),
        content=str(getattr(message, "content")),
        created_at=getattr(message, "created_at", None),
        outfit_generated=outfit_generated,
        generated_outfit_item_ids=generated_item_ids,
        identity_topic=identity_topic,
        clarification_field=clarification_field,
    )


def _apply_active_outfit_intent_answer(state: OutfitRequestState, normalized: str) -> OutfitRequestState:
    """Record whether the user wants to finish the current look or start fresh."""
    if any(token in normalized for token in ("new", "fresh", "another", "start over", "from scratch")):
        return OutfitRequestState()
    return replace(state, pending_field=None)


def _apply_style_answer(state: OutfitRequestState, normalized: str) -> OutfitRequestState:
    """Apply a style clarification answer with creativity mapping."""
    style = _STYLE_ALIASES.get(normalized) or normalized.replace(" ", "_")
    creativity = _BOLDNESS_ALIASES.get(normalized)
    if creativity is None and style == "classic":
        creativity = 2
    elif creativity is None and style in {"bold", "editorial", "colorful"}:
        creativity = 4 if style == "colorful" else 5
    elif creativity is None and style == "minimal":
        creativity = 2
    updates: dict[str, object] = {"style": style}
    if creativity is not None:
        updates["creativity_level"] = creativity
    return replace(state, **updates)


def _apply_boldness_answer(state: OutfitRequestState, normalized: str) -> OutfitRequestState:
    """Apply a boldness clarification answer."""
    if normalized in _STYLE_ALIASES:
        return _apply_style_answer(state, normalized)
    creativity = _BOLDNESS_ALIASES.get(normalized, 3)
    style = state.style
    if creativity >= 5:
        style = style or "editorial"
    elif creativity >= 4:
        style = style or "bold"
    elif creativity <= 2:
        style = style or "classic"
    return replace(state, style=style, creativity_level=creativity)


def _normalize_short_answer(message: str) -> str:
    return message.strip().lower().rstrip(".!?")


def _token_matches(token: str, text: str) -> bool:
    if any("\u0590" <= char <= "\u05ff" for char in token):
        return token in text
    if " " in token:
        return token in text
    return bool(re.search(rf"\b{re.escape(token)}\b", text))


def _extract_occasion(text: str) -> str | None:
    if text in _OCCASION_ALIASES:
        return _OCCASION_ALIASES[text]
    for token in (
        "university",
        "college",
        "campus",
        "classes",
        "school",
        "class",
        "בית ספר",
        "לבית ספר",
    ):
        if _token_matches(token, text):
            return "school"
    for token, value in sorted(_OCCASION_ALIASES.items(), key=lambda item: len(item[0]), reverse=True):
        if _token_matches(token, text):
            return value
    return None


_FREE_TEXT_OCCASION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"מסיבת\s+בנות"), "מסיבת בנות"),
    (re.compile(r"girls['’]?\s*night", re.I), "girls night"),
    (re.compile(r"עם\s+חברות"), "עם חברות"),
)


def extract_free_text_occasion(text: str) -> str | None:
    """Preserve the user's occasion wording when it is more specific than the canonical label."""
    for pattern, label in _FREE_TEXT_OCCASION_PATTERNS:
        if pattern.search(text):
            return label
    return None


def extract_activity(text: str) -> str | None:
    """Map distinctive social contexts that the occasion enum cannot fully represent."""
    lowered = text.lower()
    if extract_free_text_occasion(text) in {"מסיבת בנות", "girls night", "עם חברות"}:
        return "girls_night"
    if "night out" in lowered:
        return "night_out"
    return None


def _extract_style_from_text(text: str) -> str | None:
    for phrase, value in _STYLE_ALIASES.items():
        if re.search(rf"\b{re.escape(phrase)}\b", text):
            return value
    return None


def _extract_creativity_from_text(text: str) -> int | None:
    if re.search(r"\bvery bold\b", text):
        return 5
    if re.search(r"\b(bold|colorful|statement|editorial)\b", text):
        return 4
    if re.search(r"\b(elegant|refined|classic)\b", text):
        return 2
    if re.search(r"\b(minimal|understated)\b", text):
        return 2
    return None


def build_outfit_request_state_for_message(
    history: list[ConversationHistoryEntry],
    message: str,
    *,
    base_state: OutfitRequestState | None = None,
) -> OutfitRequestState:
    """Rebuild consultation state from history and apply the current user message."""
    state = (
        base_state
        if base_state is not None
        else OutfitRequestStateMachine.build_from_history(history)
    )
    return OutfitRequestStateMachine.apply_current_message(state, message)


__all__ = [
    "OutfitRequestState",
    "OutfitRequestStateMachine",
    "build_outfit_request_state_for_message",
    "conversation_history_entry_from_message",
    "extract_color_constraints",
    "is_competing_intent_message",
    "is_general_chat_message",
    "is_outfit_confirmation",
]
