"""Evaluate whether enough context exists to build an outfit."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeContext
from app.ai.persona.conversation_context import ConversationContextAnalyzer
from app.ai.persona.expressions import clarification_for
from app.ai.recommendation.occasion_context import derive_dress_code, extract_participant_role
from app.ai.recommendation.outfit_request_state import (
    OutfitRequestState,
    build_outfit_request_state_for_message,
    extract_activity,
    extract_color_constraints,
    extract_free_text_occasion,
    is_outfit_confirmation,
)


@dataclass(frozen=True)
class OutfitReadinessResult:
    """Outcome of checking outfit-building prerequisites."""

    is_ready: bool
    occasion: str | None = None
    participant_role: str | None = None
    dress_code: str | None = None
    style: str | None = None
    season: str | None = None
    creativity_level: int | None = None
    clarification_question: str | None = None
    missing_fields: tuple[str, ...] = ()
    free_text_occasion: str | None = None
    activity: str | None = None


_VAGUE_OUTFIT_PHRASES: tuple[str, ...] = (
    "build me an outfit",
    "build an outfit",
    "build a look",
    "create a look",
    "create an outfit",
    "put together",
    "help me get dressed",
    "dress me",
)

_OCCASION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"מסיבת\s+בנות|עם\s+חברות|girls['’]?\s*night", re.I), "party"),
    (re.compile(r"מסיבה"), "party"),
    (re.compile(r"חתונה"), "wedding"),
    (re.compile(r"אירוע"), "party"),
    (re.compile(r"עבודה|משרד"), "work"),
    (re.compile(r"\b(work|office|meeting|business)\b", re.I), "work"),
    (re.compile(r"\b(dinner|date night|date)\b", re.I), "dinner"),
    (re.compile(r"\b(wedding|ceremony)\b", re.I), "wedding"),
    (re.compile(r"\b(party|celebration)\b", re.I), "party"),
    (re.compile(r"\b(vacation|travel|holiday)\b", re.I), "vacation"),
    (re.compile(r"\b(school|class|classes|university|college|campus)\b", re.I), "school"),
    (re.compile(r"בית\s+ספר|לבית\s+ספר"), "school"),
    (re.compile(r"\b(weekend|casual|everyday)\b", re.I), "casual"),
    (re.compile(r"היום"), "casual"),
    (re.compile(r"הערב|לערב"), "evening"),
    (re.compile(r"\b(tonight|evening|night out)\b", re.I), "evening"),
    (re.compile(r"\b(formal|gala|black tie)\b", re.I), "formal"),
)

_STYLE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bquiet luxury\b", re.I), "quiet_luxury"),
    (re.compile(r"\bold money\b", re.I), "old_money"),
    (re.compile(r"\bminimalist\b", re.I), "minimal"),
    (re.compile(r"\bscandinavian\b", re.I), "scandinavian"),
    (re.compile(r"\bdark academia\b", re.I), "dark_academia"),
    (re.compile(r"\blight academia\b", re.I), "light_academia"),
    (re.compile(r"\bcoastal\b", re.I), "coastal"),
    (re.compile(r"\bpreppy\b", re.I), "preppy"),
    (re.compile(r"\bvintage\b", re.I), "vintage"),
    (re.compile(r"\by2k\b", re.I), "y2k"),
    (re.compile(r"\bathleisure\b", re.I), "athleisure"),
    (re.compile(r"\bstreetwear\b", re.I), "streetwear"),
    (re.compile(r"\bbusiness professional\b", re.I), "business"),
    (re.compile(r"\bsmart casual\b", re.I), "smart_casual"),
    (re.compile(r"\bromantic\b", re.I), "romantic"),
    (re.compile(r"\bboho\b", re.I), "boho"),
    (re.compile(r"\beditorial\b", re.I), "editorial"),
    (re.compile(r"אלגנטי"), "elegant"),
    (re.compile(r"נוח"), "casual"),
    (re.compile(r"\bbold\b", re.I), "bold"),
    (re.compile(r"\bclassic\b", re.I), "classic"),
    (re.compile(r"\bcolorful\b", re.I), "colorful"),
    (re.compile(r"\battention[- ]?grabbing\b", re.I), "colorful"),
)

_CREATIVITY_PATTERNS: tuple[tuple[re.Pattern[str], int], ...] = (
    (re.compile(r"\bconservative\b", re.I), 1),
    (re.compile(r"\belegant\b", re.I), 2),
    (re.compile(r"אלגנטי"), 2),
    (re.compile(r"\btrendy\b", re.I), 3),
    (re.compile(r"\bbold\b", re.I), 4),
    (re.compile(r"\bdramatic\b", re.I), 5),
    (re.compile(r"\beditorial\b", re.I), 5),
    (re.compile(r"\bcolorful\b", re.I), 4),
    (re.compile(r"\battention[- ]?grabbing\b", re.I), 5),
    (re.compile(r"\bstatement\b", re.I), 5),
)

_TIME_OF_DAY_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(daytime|day time|morning|afternoon)\b", re.I), "daytime"),
    (re.compile(r"\b(evening|night|tonight)\b", re.I), "evening"),
)


class OutfitReadinessEvaluator:
    """Determine if Adèle has enough context to build an outfit confidently."""

    def __init__(
        self,
        *,
        conversation_analyzer: ConversationContextAnalyzer | None = None,
    ) -> None:
        self._conversation_analyzer = conversation_analyzer or ConversationContextAnalyzer()

    def evaluate(
        self,
        *,
        message: str,
        payload: MessageCreateRequest,
        wardrobe_context: WardrobeContext,
        conversation_seed: str = "",
        outfit_state: OutfitRequestState | None = None,
        calendar_hint: object | None = None,
    ) -> OutfitReadinessResult:
        normalized = message.strip().lower()
        history = wardrobe_context.conversation_history
        conversation = self._conversation_analyzer.analyze(message=message, history=history)
        outfit_state = build_outfit_request_state_for_message(
            history,
            message,
            base_state=outfit_state,
        )
        consultation_history = _consultation_history_window(history)
        has_color = bool(extract_color_constraints(normalized) or outfit_state.constraints)

        occasion = (
            payload.requested_occasion
            or outfit_state.occasion
            or self._resolve_occasion(None, normalized, consultation_history)
        )
        style = (
            payload.requested_style
            or outfit_state.style
            or self._resolve_style(None, normalized, consultation_history)
        )
        if style is not None:
            style = self._normalize_style_value(style)
        season = (
            payload.requested_season
            or outfit_state.season
            or self._resolve_season(None, normalized, wardrobe_context, consultation_history)
        )
        creativity = payload.creativity_level or outfit_state.creativity_level or self._extract_creativity(normalized)
        time_of_day = self._extract_time_of_day(normalized)
        participant_role = outfit_state.participant_role or self._resolve_participant_role(consultation_history)
        dress_code = outfit_state.dress_code or derive_dress_code(
            participant_role=participant_role,
            occasion=occasion,
        )

        if occasion is None:
            occasion = self._infer_occasion_from_time_of_day(time_of_day)

        if calendar_hint is None:
            calendar_hint = getattr(wardrobe_context, "calendar_event", None)

        calendar_occasion = getattr(calendar_hint, "occasion", None) if calendar_hint is not None else None
        calendar_dress_code = getattr(calendar_hint, "dress_code", None) if calendar_hint is not None else None
        styling_target_date = getattr(wardrobe_context, "styling_target_date", None)
        if styling_target_date is not None and isinstance(calendar_occasion, str) and calendar_occasion.strip():
            occasion = calendar_occasion.strip()
        elif occasion is None and isinstance(calendar_occasion, str) and calendar_occasion.strip():
            occasion = calendar_occasion.strip()
        if (dress_code is None or not str(dress_code).strip()) and isinstance(calendar_dress_code, str):
            dress_code = calendar_dress_code.strip() or dress_code

        if occasion is not None:
            occasion = self._normalize_occasion_value(occasion)

        free_text_occasion = (
            outfit_state.free_text_occasion
            or extract_free_text_occasion(message)
            or extract_free_text_occasion(normalized)
        )
        activity = outfit_state.activity or extract_activity(message) or extract_activity(normalized)

        if occasion is None and calendar_hint is None and (
            "today" in normalized or "היום" in normalized
        ):
            occasion = "casual"

        if occasion is None and has_color:
            occasion = "casual"

        if occasion is None and (style or creativity is not None):
            occasion = "casual"

        if occasion is None and getattr(payload, "must_include_item_ids", None):
            occasion = "casual"

        if conversation.is_outfit_follow_up and occasion:
            return OutfitReadinessResult(
                is_ready=True,
                occasion=occasion,
                participant_role=participant_role,
                dress_code=dress_code,
                style=style,
                season=season,
                creativity_level=creativity,
            )

        is_vague = outfit_state.vague_request or any(
            phrase in normalized for phrase in _VAGUE_OUTFIT_PHRASES
        )
        has_specific_goal = (
            self._has_specific_outfit_goal(normalized)
            or has_color
            or participant_role is not None
            or calendar_hint is not None
            or bool(free_text_occasion)
            or bool(activity)
            or bool(getattr(payload, "must_include_item_ids", None))
        )
        locale = _locale_from_message(payload.locale, message)

        if occasion is None:
            return OutfitReadinessResult(
                is_ready=False,
                style=style,
                season=season,
                creativity_level=creativity,
                participant_role=participant_role,
                dress_code=dress_code,
                clarification_question=clarification_for(
                    "occasion",
                    conversation_seed or message,
                    locale=locale,
                ),
                missing_fields=("occasion",),
                free_text_occasion=free_text_occasion,
                activity=activity,
            )

        if (
            outfit_state.vague_request
            and style is None
            and creativity is None
            and not has_color
            and not has_specific_goal
            and occasion is None
            and outfit_state.pending_field not in {"style", "boldness"}
            and participant_role is None
        ):
            return OutfitReadinessResult(
                is_ready=False,
                occasion=occasion,
                participant_role=participant_role,
                dress_code=dress_code,
                season=season,
                creativity_level=creativity,
                clarification_question=clarification_for(
                    "boldness",
                    conversation_seed or message,
                    locale=locale,
                ),
                missing_fields=("boldness",),
                free_text_occasion=free_text_occasion,
                activity=activity,
            )

        if is_outfit_confirmation(normalized) and occasion is not None:
            return OutfitReadinessResult(
                is_ready=True,
                occasion=occasion,
                participant_role=participant_role,
                dress_code=dress_code,
                style=style,
                season=season,
                creativity_level=creativity,
            )

        if is_vague and not has_specific_goal:
            if (
                time_of_day is None
                and occasion in {"casual", "dinner", "party"}
                and style is None
                and outfit_state.pending_field != "time_of_day"
            ):
                if occasion not in {"dinner", "party", "evening", "formal", "wedding", "work", "vacation"}:
                    return OutfitReadinessResult(
                        is_ready=False,
                        occasion=occasion,
                        style=style,
                        season=season,
                        creativity_level=creativity,
                        clarification_question=clarification_for(
                            "time_of_day",
                            conversation_seed or message,
                            locale=locale,
                        ),
                        missing_fields=("time_of_day",),
                    )

        if (
            season is None
            and calendar_hint is None
            and self._season_may_matter(
                normalized,
                occasion,
                wardrobe_context,
                style=style,
            )
        ):
            return OutfitReadinessResult(
                is_ready=False,
                occasion=occasion,
                style=style,
                creativity_level=creativity,
                clarification_question=clarification_for(
                    "season",
                    conversation_seed or message,
                    locale=locale,
                ),
                missing_fields=("season",),
            )

        return OutfitReadinessResult(
            is_ready=True,
            occasion=occasion,
            participant_role=participant_role,
            dress_code=dress_code,
            style=style,
            season=season,
            creativity_level=creativity,
            free_text_occasion=free_text_occasion,
            activity=activity,
        )

    @staticmethod
    def _resolve_participant_role(
        history: list[ConversationHistoryEntry],
    ) -> str | None:
        for entry in reversed(history):
            if entry.role != "user":
                continue
            role = extract_participant_role(entry.content)
            if role is not None:
                return role
        return None

    @staticmethod
    def _normalize_style_value(value: str) -> str:
        lowered = value.strip().lower()
        aliases = {
            "quiet luxury": "quiet_luxury",
            "old money": "old_money",
            "smart casual": "smart_casual",
            "business professional": "business",
        }
        return aliases.get(lowered, lowered.replace(" ", "_"))

    @staticmethod
    def _normalize_occasion_value(value: str) -> str:
        lowered = value.strip().lower()
        for token, mapped in (
            ("wedding", "wedding"),
            ("dinner", "dinner"),
            ("work", "work"),
            ("office", "work"),
            ("party", "party"),
            ("vacation", "vacation"),
            ("school", "school"),
            ("class", "school"),
            ("campus", "school"),
            ("university", "school"),
            ("college", "school"),
            ("casual", "casual"),
            ("evening", "evening"),
            ("formal", "formal"),
        ):
            if re.search(rf"\b{token}\b", lowered):
                return mapped
        return lowered.replace(" ", "_")

    @staticmethod
    def _resolve_occasion(
        explicit: str | None,
        message: str,
        history: list[ConversationHistoryEntry],
    ) -> str | None:
        if explicit and explicit.strip():
            return explicit.strip().lower()
        extracted = OutfitReadinessEvaluator._extract_from_patterns(message, _OCCASION_PATTERNS)
        if extracted:
            return extracted
        return OutfitReadinessEvaluator._extract_from_history(history, _OCCASION_PATTERNS)

    @staticmethod
    def _resolve_style(
        explicit: str | None,
        message: str,
        history: list[ConversationHistoryEntry],
    ) -> str | None:
        if explicit and explicit.strip():
            return explicit.strip().lower().replace(" ", "_")
        extracted = OutfitReadinessEvaluator._extract_from_patterns(message, _STYLE_PATTERNS)
        if extracted:
            return extracted
        return OutfitReadinessEvaluator._extract_from_history(history, _STYLE_PATTERNS)

    @staticmethod
    def _resolve_season(
        explicit: str | None,
        message: str,
        wardrobe_context: WardrobeContext,
        history: list[ConversationHistoryEntry],
    ) -> str | None:
        if explicit and explicit.strip():
            return explicit.strip().lower()
        for token in ("summer", "winter", "spring", "autumn", "fall"):
            if token in message:
                return "autumn" if token == "fall" else token
        from_history = OutfitReadinessEvaluator._extract_from_history(
            history,
            ((re.compile(r"\b(summer|winter|spring|autumn|fall)\b", re.I), "season"),),
        )
        if from_history == "season":
            for entry in reversed(history):
                for token in ("summer", "winter", "spring", "autumn", "fall"):
                    if token in entry.content.lower():
                        return "autumn" if token == "fall" else token
        prefs = wardrobe_context.user_preferences.requested_season
        if prefs:
            return prefs.lower()
        return None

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
            found = OutfitReadinessEvaluator._extract_from_patterns(
                entry.content.lower(),
                patterns,
            )
            if found:
                return found
        return None

    @staticmethod
    def _extract_creativity(message: str) -> int | None:
        for pattern, level in _CREATIVITY_PATTERNS:
            if pattern.search(message):
                return level
        return None

    @staticmethod
    def _extract_time_of_day(message: str) -> str | None:
        return OutfitReadinessEvaluator._extract_from_patterns(message, _TIME_OF_DAY_PATTERNS)

    @staticmethod
    def _infer_occasion_from_time_of_day(time_of_day: str | None) -> str | None:
        if time_of_day == "evening":
            return "evening"
        if time_of_day == "daytime":
            return "casual"
        return None

    @staticmethod
    def _has_specific_outfit_goal(message: str) -> bool:
        return any(
            token in message
            for token in (
                "wear to",
                "wear for",
                "outfit for",
                "look for",
                "what should i wear",
                "what to wear",
                "today",
                "tonight",
                "tomorrow",
                "היום",
                "מחר",
                "הערב",
                "לערב",
                "מסיבה",
                "מסיבת",
                "חברות",
                "אירוע",
                "עבודה",
                "לעבודה",
                "משרד",
                "אלגנטי",
                "party",
                "office",
                "work",
                "elegant",
                "girls night",
                "tonight",
                "school",
                "class",
                "campus",
                "university",
                "college",
                "בית ספר",
                "לבית ספר",
            )
        )

    @staticmethod
    def _season_may_matter(
        message: str,
        occasion: str,
        wardrobe_context: WardrobeContext,
        *,
        style: str | None = None,
    ) -> bool:
        if any(
            token in message
            for token in ("summer", "winter", "spring", "autumn", "fall", "weather", "cold", "hot")
        ):
            return False
        if wardrobe_context.user_preferences.requested_season:
            return False
        if occasion == "vacation" and style is None:
            return True
        return False


def _locale_from_message(explicit: str | None, message: str) -> str | None:
    from app.ai.services.response_language import resolve_response_language

    return resolve_response_language(content=message, ui_locale=explicit).resolved_response_language


def _consultation_history_window(
    history: list[ConversationHistoryEntry],
) -> list[ConversationHistoryEntry]:
    """Return only messages belonging to the current outfit consultation."""
    window: list[ConversationHistoryEntry] = []
    for entry in history:
        if entry.role == "assistant" and entry.outfit_generated:
            window = []
            continue
        window.append(entry)
    return window
