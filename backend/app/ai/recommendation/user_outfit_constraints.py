"""Parse explicit user outfit constraints from natural language."""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from app.ai.intelligence.color_utils import (
    collect_garment_colors,
    expand_requested_color,
    outfit_matches_requested_colors,
)
from app.ai.recommendation.outfit_completeness import is_complete_outfit_request
from app.ai.recommendation.outfit_readiness import _consultation_history_window
from app.ai.recommendation.outfit_request_state import extract_color_constraints
from app.ai.recommendation.outfit_validator import category_bucket
from app.ai.recommendation.outfit_refinement import OutfitRefinementContext
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeItemContext

_REQUIRED_GARMENT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:using|use|with|featuring|include|wear)\s+(?:my|the)\s+(.+?)(?:\.|,|$|\band\b)", re.I),
    re.compile(r"\b(?:my|the)\s+(.+?\b(?:dress|gown|blazer|jacket|skirt|trousers|pants|heels|shoes|top|blouse))\b", re.I),
    re.compile(r"\bbuild(?:\s+\w+){0,6}\s+(?:around|with)\s+(?:my|the)\s+(.+?)(?:\.|,|$)", re.I),
    re.compile(r"עם\s+(?:ה)?פריט(?:\s+ה(?P<he_color>אדום|אדומה|ורוד|שחור|שחורה|לבן))?"),
    re.compile(r"עם\s+(ה.+?)(?:\.|$| ו)"),
)

_EXCLUDED_COLOR_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bno\s+(black|white|navy|beige|red|pink|brown|grey|gray)\b", re.I),
    re.compile(r"\bwithout\s+(black|white|navy|beige|red|pink|brown|grey|gray)\b", re.I),
    re.compile(r"\bdon'?t\s+use\s+(black|white|navy|beige|red|pink|brown|grey|gray)\b", re.I),
)

_NO_HEELS_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:no|without|don'?t\s+use)\s+heels?\b", re.I),
    re.compile(r"\b(?:no|without)\s+(?:high\s+)?heels?\b", re.I),
    re.compile(r"לא לובשת עקב"),
    re.compile(r"בלי עקב"),
    re.compile(r"בלי עקבים"),
)


def explicitly_requests_no_heels(message: str) -> bool:
    """Return True only when the current user text explicitly forbids heels."""
    normalized = message.strip().lower()
    return any(pattern.search(normalized) for pattern in _NO_HEELS_PATTERNS)

_ONLY_DRESSES_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bonly\s+dresses?\b", re.I),
    re.compile(r"\bdress(?:es)?\s+only\b", re.I),
)

_SURPRISE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsurprise me\b", re.I),
    re.compile(r"\bsomething different\b", re.I),
    re.compile(r"\bbe creative\b", re.I),
    re.compile(r"\bshow me something new\b", re.I),
)

_HOT_WEATHER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:hot|warm|heat|humid|summer|summery|lightweight|light|breathable)\b", re.I),
    re.compile(r"חם|חמה|חמים|חמסין|קיץ|בקיץ|קייצי|קליל|קלילה"),
)

_COLD_WEATHER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:cold|chilly|cool evening|winter|freezing)\b", re.I),
    re.compile(r"קר|קרה|קריר|חורף|בחורף"),
)

_RAIN_WEATHER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:rain|rainy|wet|storm|stormy)\b", re.I),
    re.compile(r"גשם|גשום|רטוב|סערה"),
)

_REFINEMENT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:actually|instead|rather)\b", re.I),
    re.compile(r"\bmake it more\b", re.I),
    re.compile(r"\bmore elegant\b", re.I),
    re.compile(r"\bless bold\b", re.I),
)


@dataclass(frozen=True)
class UserOutfitConstraints:
    """Hard and soft constraints extracted from user language."""

    required_item_ids: tuple[UUID, ...] = ()
    requested_colors: tuple[str, ...] = ()
    excluded_colors: tuple[str, ...] = ()
    excluded_categories: tuple[str, ...] = ()
    no_heels: bool = False
    only_dresses: bool = False
    surprise_mode: bool = False
    creative_exploration: bool = False
    wardrobe_only: bool = False
    require_complete_outfit: bool = False
    matched_garment_phrase: str | None = None
    locked_item_ids: tuple[UUID, ...] = ()
    excluded_item_ids: tuple[UUID, ...] = ()
    refinement: OutfitRefinementContext | None = None
    temperature_intent: str | None = None
    weather_intent: str | None = None


def parse_user_outfit_constraints(
    message: str,
    *,
    wardrobe_items: list[WardrobeItemContext],
    history: list[ConversationHistoryEntry] | None = None,
    extra_required_item_ids: tuple[UUID, ...] = (),
    extra_no_heels: bool = False,
) -> UserOutfitConstraints:
    """Extract outfit constraints from the latest message and recent history."""
    normalized = message.strip().lower()
    texts = [normalized]
    if history:
        window = _consultation_history_window(history)
        for entry in reversed(window):
            if entry.role != "user":
                continue
            texts.append(entry.content.strip().lower())
            if len(texts) >= 6:
                break

    required_ids: list[UUID] = []
    matched_phrase: str | None = None
    for text in texts:
        for pattern in _REQUIRED_GARMENT_PATTERNS:
            match = pattern.search(text)
            if not match:
                continue
            phrase = ""
            if match.lastindex:
                phrase = (match.group(1) or "").strip()
            if not phrase:
                phrase = (match.groupdict().get("he_color") or "").strip() or match.group(0).strip()
            item_id = _match_garment_phrase(phrase, wardrobe_items)
            if item_id is not None and item_id not in required_ids:
                required_ids.append(item_id)
                matched_phrase = phrase

    for item_id in extra_required_item_ids:
        if item_id not in required_ids:
            required_ids.append(item_id)

    if not required_ids:
        unique_color = _unique_item_for_requested_color(normalized, wardrobe_items)
        if unique_color is not None:
            required_ids.append(unique_color)

    excluded_colors: list[str] = []
    for pattern in _EXCLUDED_COLOR_PATTERNS:
        for match in pattern.finditer(normalized):
            color = match.group(1).lower()
            if color not in excluded_colors:
                excluded_colors.append(color)

    no_heels = bool(extra_no_heels) or explicitly_requests_no_heels(message)
    only_dresses = any(pattern.search(text) for text in texts for pattern in _ONLY_DRESSES_PATTERNS)
    surprise_mode = any(pattern.search(text) for text in texts for pattern in _SURPRISE_PATTERNS)
    creative_exploration = surprise_mode or any(
        token in normalized
        for token in (
            "creative",
            "unique",
            "interesting",
            "unexpected",
            "something different",
            "surprise",
            "colorful",
            "statement",
            "bold",
        )
    )
    wardrobe_only = (
        ("only" in normalized and "wardrobe" in normalized)
        or "from my wardrobe" in normalized
        or bool(re.search(r"what\s+\w+\s+from\s+my\s+wardrobe", normalized))
    )
    require_complete_outfit = any(is_complete_outfit_request(text) for text in texts)

    excluded_categories: list[str] = []

    requested_colors: list[str] = []
    for text in texts:
        for color in extract_color_constraints(text):
            if color not in requested_colors and color not in excluded_colors:
                requested_colors.append(color)
    temperature_intent = _extract_temperature_intent(texts)
    weather_intent = (
        "rain"
        if any(pattern.search(text) for text in texts for pattern in _RAIN_WEATHER_PATTERNS)
        else None
    )

    return UserOutfitConstraints(
        required_item_ids=tuple(required_ids),
        requested_colors=tuple(requested_colors),
        excluded_colors=tuple(excluded_colors),
        excluded_categories=tuple(excluded_categories),
        no_heels=no_heels,
        only_dresses=only_dresses,
        surprise_mode=surprise_mode,
        creative_exploration=creative_exploration,
        wardrobe_only=wardrobe_only,
        require_complete_outfit=require_complete_outfit,
        matched_garment_phrase=matched_phrase,
        locked_item_ids=(),
        excluded_item_ids=(),
        temperature_intent=temperature_intent,
        weather_intent=weather_intent,
    )


def merge_constraints_from_history(
    current: UserOutfitConstraints,
    *,
    history: list[ConversationHistoryEntry],
    wardrobe_items: list[WardrobeItemContext],
) -> UserOutfitConstraints:
    """Carry forward required garments unless the user explicitly changes direction."""
    if current.required_item_ids:
        return current
    required_ids: list[UUID] = []
    for entry in reversed(history):
        if entry.role != "user":
            continue
        if any(pattern.search(entry.content) for pattern in _REFINEMENT_PATTERNS):
            break
        parsed = parse_user_outfit_constraints(
            entry.content,
            wardrobe_items=wardrobe_items,
        )
        for item_id in parsed.required_item_ids:
            if item_id not in required_ids:
                required_ids.append(item_id)
        if required_ids:
            break
    if not required_ids:
        return current
    return UserOutfitConstraints(
        required_item_ids=tuple(required_ids),
        requested_colors=current.requested_colors,
        excluded_colors=current.excluded_colors,
        excluded_categories=current.excluded_categories,
        no_heels=current.no_heels,
        only_dresses=current.only_dresses,
        surprise_mode=current.surprise_mode,
        creative_exploration=current.creative_exploration,
        wardrobe_only=current.wardrobe_only,
        require_complete_outfit=current.require_complete_outfit,
        matched_garment_phrase=current.matched_garment_phrase,
        locked_item_ids=current.locked_item_ids,
        excluded_item_ids=current.excluded_item_ids,
        refinement=current.refinement,
        temperature_intent=current.temperature_intent,
        weather_intent=current.weather_intent,
    )


def has_hard_constraints(constraints: UserOutfitConstraints) -> bool:
    """Return True when any hard user constraint is active."""
    return bool(
        constraints.required_item_ids
        or constraints.requested_colors
        or constraints.excluded_colors
        or constraints.no_heels
        or constraints.only_dresses
        or constraints.temperature_intent
        or constraints.weather_intent
        or constraints.locked_item_ids
        or constraints.excluded_item_ids
        or (
            constraints.refinement is not None
            and constraints.refinement.require_different_outfit
            and bool(constraints.refinement.rejected_signatures)
        )
    )


def heels_must_include_conflict(
    constraints: UserOutfitConstraints,
    items_by_id: dict[UUID, WardrobeItemContext],
) -> bool:
    """True when must-include footwear is heeled and no_heels is also required."""
    if not constraints.no_heels:
        return False
    from app.ai.recommendation.footwear import is_heeled_footwear

    for item_id in (*constraints.required_item_ids, *constraints.locked_item_ids):
        item = items_by_id.get(item_id)
        if item is not None and is_heeled_footwear(item):
            return True
    return False


def hard_constraint_failure_reason(constraints: UserOutfitConstraints) -> str:
    """Return the most specific failure reason for unsatisfied hard constraints."""
    if set(constraints.required_item_ids).intersection(constraints.excluded_item_ids):
        return "required_excluded_item_conflict"
    if set(constraints.locked_item_ids).intersection(constraints.excluded_item_ids):
        return "locked_excluded_item_conflict"
    if constraints.requested_colors:
        return "missing_requested_color"
    if constraints.required_item_ids:
        return "missing_required_item"
    if constraints.excluded_colors:
        return "excluded_color_only"
    if constraints.no_heels:
        return "no_non_heel_footwear"
    if constraints.only_dresses:
        return "dress_only_unavailable"
    if constraints.temperature_intent == "hot":
        return "hot_weather_compatible_outfit_unavailable"
    if constraints.temperature_intent == "cold":
        return "cold_weather_compatible_outfit_unavailable"
    if constraints.weather_intent == "rain":
        return "rain_compatible_outfit_unavailable"
    if constraints.locked_item_ids:
        return "locked_items_unavailable"
    if constraints.excluded_item_ids:
        return "excluded_item_still_selected"
    if (
        constraints.refinement is not None
        and constraints.refinement.require_different_outfit
        and constraints.refinement.rejected_signatures
    ):
        return "previous_outfit_not_excluded"
    return "constraint_unsatisfied"


def candidate_satisfies_constraints(
    item_ids: tuple[UUID, ...],
    *,
    constraints: UserOutfitConstraints,
    items_by_id: dict[UUID, WardrobeItemContext],
) -> bool:
    """Return True when a candidate honors hard user constraints."""
    if constraints.required_item_ids:
        required = set(constraints.required_item_ids)
        if not required.issubset(set(item_ids)):
            return False

    if constraints.locked_item_ids:
        locked = set(constraints.locked_item_ids)
        if not locked.issubset(set(item_ids)):
            return False

    if constraints.excluded_item_ids:
        excluded = set(constraints.excluded_item_ids)
        if excluded.intersection(item_ids):
            return False

    refinement = constraints.refinement
    if (
        refinement is not None
        and refinement.require_different_outfit
        and refinement.rejected_signatures
    ):
        candidate_set = frozenset(item_ids)
        if any(candidate_set == frozenset(signature) for signature in refinement.rejected_signatures):
            return False

    pieces = [items_by_id[item_id] for item_id in item_ids if item_id in items_by_id]
    garment_color_groups = [
        collect_garment_colors(item.color)
        for item in pieces
    ]
    if constraints.requested_colors and not outfit_matches_requested_colors(
        garment_color_groups,
        constraints.requested_colors,
    ):
        return False

    for item in pieces:
        garment_colors = collect_garment_colors(item.color)
        for excluded in constraints.excluded_colors:
            forbidden = expand_requested_color(excluded)
            if any(color in forbidden for color in garment_colors):
                return False
        bucket = category_bucket(item.category, item.name, metadata=item.fashion_metadata)
        if bucket in constraints.excluded_categories:
            return False
        if constraints.only_dresses and bucket != "dress":
            return False
        if constraints.no_heels and bucket == "shoe":
            from app.ai.recommendation.footwear import is_heeled_footwear

            if is_heeled_footwear(item):
                return False
    return True


def _unique_item_for_requested_color(
    message: str,
    wardrobe_items: list[WardrobeItemContext],
) -> UUID | None:
    """If the user names a color and exactly one owned item has it, lock that item."""
    if "פריט" not in message and "this piece" not in message.lower() and "the red" not in message.lower():
        if "האדום" not in message and "האדומה" not in message:
            return None
    colors = extract_color_constraints(message)
    if len(colors) != 1:
        return None
    color = colors[0]
    matches = [
        item
        for item in wardrobe_items
        if color in collect_garment_colors(item.color)
        or (item.color or "").lower() == color
    ]
    if len(matches) == 1:
        return matches[0].id
    return None


def _extract_temperature_intent(texts: list[str]) -> str | None:
    hot = any(pattern.search(text) for text in texts for pattern in _HOT_WEATHER_PATTERNS)
    cold = any(pattern.search(text) for text in texts for pattern in _COLD_WEATHER_PATTERNS)
    if hot and not cold:
        return "hot"
    if cold and not hot:
        return "cold"
    return None


def _match_garment_phrase(
    phrase: str,
    wardrobe_items: list[WardrobeItemContext],
) -> UUID | None:
    cleaned = phrase.strip().lower().rstrip(".!?")
    if not cleaned:
        return None

    best_id: UUID | None = None
    best_score = 0.0
    for item in wardrobe_items:
        name = item.name.lower()
        color = (item.color or "").lower()
        category = item.category.lower()
        score = 0.0
        if cleaned == name:
            score += 5.0
        elif cleaned in name or name in cleaned:
            score += 3.0
        if color and color in cleaned:
            score += 2.0
        for token in cleaned.split():
            if len(token) < 3:
                continue
            if token in name:
                score += 1.0
            if token in category:
                score += 0.75
            if token in color:
                score += 0.75
        if score > best_score:
            best_score = score
            best_id = item.id
    return best_id if best_score >= 2.0 else None
