"""Detect and parse outfit refinement requests after a generated look."""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from app.ai.recommendation.outfit_intent_patterns import is_outfit_generation_request
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeItemContext

_REFINEMENT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bmore bold\b|\bbolder\b|\bsomething bold\b|\bmake it bold\b|\bturn up the bold\b", re.I), "bold"),
    (re.compile(r"\bmore colorful\b|\badd color\b|\bmore colour\b|\bbrighter\b|\bmore vibrant\b", re.I), "colorful"),
    (re.compile(r"\bmore elegant\b|\bdressier\b|\bmore formal\b|\bmore refined\b|\bmore polished\b|\bmake it more elegant\b", re.I), "elegant"),
    (re.compile(r"\bmore casual\b|\bmore relaxed\b|\bdress down\b|\bless formal\b|\btry a more casual\b", re.I), "casual"),
    (re.compile(r"\bless bold\b|\bmore subtle\b|\bmore understated\b|\btoned down\b", re.I), "subtle"),
    (re.compile(r"\bremove black\b|\bno black\b|\bwithout black\b|\bdon'?t use black\b", re.I), "remove_black"),
    (
        re.compile(
            r"\b(?:swap|change|replace)\b|\binstead\b|"
            r"\bdifferent\s+(?:shoes|jacket|top|bottom|blazer|coat|bag|trousers|pants|dress|skirt|blouse|shirt)\b",
            re.I,
        ),
        "swap",
    ),
    (
        re.compile(
            r"\b(?:remove|drop|without)\s+(?:the\s+)?(?:shoes|jacket|top|bottom|blazer|coat|bag|dress|skirt|blouse|shirt)\b|"
            r"\bno\s+(?:jacket|blazer|coat|bag)\b",
            re.I,
        ),
        "swap",
    ),
    (
        re.compile(
            r"\b(?:don'?t|do not)\s+(?:like|love)\b|\bnot for me\b|\bnot feeling\b|\bnot right\b|\bno thanks\b",
            re.I,
        ),
        "different",
    ),
    (
        re.compile(
            r"\banother\s+(?:option|outfit|look|one|idea|suggestion)\b|"
            r"\bdifferent\s+(?:option|outfit|look|one|idea)\b|"
            r"\b(?:show|give)\s+me\s+(?:another|something\s+(?:else|different|new|bolder|more))\b|"
            r"\b(?:generate|create|suggest)\s+(?:one\s+)?more\b|"
            r"\b(?:one|another)\s+more\b|"
            r"\btry\s+again\b|"
            r"\bsomething\s+else\b",
            re.I,
        ),
        "different",
    ),
    (re.compile(r"יותר\s+נועז|נועז\s+יותר"), "bold"),
    (re.compile(r"^יותר\s+אלגנט"), "elegant"),
    (re.compile(r"^יותר\s+קז"), "casual"),
    (re.compile(r"עוד\s+אחד|תני\s+לי\s+עוד|עוד\s+לוק|^(?:אחרת|אחר)$"), "different"),
    (re.compile(r"בלי\s+עקבים"), "swap"),
    (re.compile(r"בלי\s+(?:ה)?(?:ז['׳]?קט|זקט|מעיל|תיק)|ללא\s+(?:ה)?(?:ז['׳]?קט|זקט|מעיל|תיק)"), "swap"),
    (re.compile(r"(?:ת|ה)חליפ[יי]?\s+(?:רק\s+)?(?:את\s+)?הנעליים"), "swap"),
    (re.compile(r"(?:ת|ה)חליפ[יי]?\s+(?:רק\s+)?(?:את\s+)?"), "swap"),
)

_SLOT_PHRASES: tuple[tuple[str, str], ...] = (
    ("shoes", "shoes"),
    ("shoe", "shoes"),
    ("footwear", "shoes"),
    ("heels", "shoes"),
    ("loafers", "shoes"),
    ("boots", "shoes"),
    ("sneakers", "shoes"),
    ("flats", "shoes"),
    ("jacket", "outerwear"),
    ("blazer", "outerwear"),
    ("coat", "outerwear"),
    ("outerwear", "outerwear"),
    ("bag", "bag"),
    ("handbag", "bag"),
    ("top", "top"),
    ("blouse", "top"),
    ("shirt", "top"),
    ("sweater", "top"),
    ("bottom", "bottom"),
    ("trousers", "bottom"),
    ("pants", "bottom"),
    ("skirt", "bottom"),
    ("נעליים", "shoes"),
    ("עקבים", "shoes"),
    ("נעל", "shoes"),
    ("תיק", "bag"),
    ("חולצה", "top"),
    ("עליון", "top"),
    ("ז'קט", "outerwear"),
    ("זקט", "outerwear"),
    ("מעיל", "outerwear"),
    ("dress", "dress"),
)

_CHANGE_ONLY_PATTERN = re.compile(
    r"\b(?:change|swap|replace)\s+only\s+(?:the\s+)?(.+?)(?:\.|,|$|\band\b)",
    re.I,
)
_CHANGE_ONLY_HE_PATTERN = re.compile(
    r"(?:ת|ה)חליפ[יי]?\s+רק\s+את\s+(.+?)(?:\.|$)",
)
_SLOT_TARGET_HE_PATTERN = re.compile(
    r"(?:ת|ה)חליפ[יי]?\s+(?:את\s+)?(.+?)(?:\.|$)",
)
_KEEP_EXCEPT_PATTERN = re.compile(
    r"\bkeep\s+(?:everything|all)(?:\s+else)?\s+except\s+(?:the\s+)?(.+?)(?:\.|,|$|\band\b)",
    re.I,
)
_SLOT_TARGET_PATTERN = re.compile(
    r"\b(?:change|swap|replace)\s+(?:the\s+)?(.+?)(?:\.|,|$|\bonly\b|\band\b)",
    re.I,
)
_REMOVE_SLOT_PATTERN = re.compile(
    r"\b(?:remove|drop|without|no)\s+(?:the\s+)?(.+?)(?:\.|,|$|\band\b)",
    re.I,
)
_REMOVE_SLOT_HE_PATTERN = re.compile(
    r"(?:בלי|ללא|תסיר[יי]?|הסיר[יי]?)\s+(?:את\s+)?(.+?)(?:\.|$)",
)
_DIFFERENT_SLOT_PATTERN = re.compile(
    r"\bdifferent\s+(.+?)(?:\.|,|$|\band\b|\binstead\b|\bplease\b)",
    re.I,
)
_PREFER_DIFFERENT_PATTERN = re.compile(
    r"\b(?:i\s+)?(?:would\s+)?(?:like|want|need|prefer)\s+(?:some\s+)?different\s+(.+?)(?:\.|,|$|\band\b)",
    re.I,
)


@dataclass(frozen=True)
class OutfitRefinementContext:
    """Structured refinement intent applied on top of the previous outfit."""

    base_item_ids: tuple[UUID, ...]
    refinement_kind: str
    increase_boldness: bool = False
    increase_color: bool = False
    increase_elegance: bool = False
    increase_casual: bool = False
    excluded_colors: tuple[str, ...] = ()
    require_different_outfit: bool = True
    rejected_signatures: tuple[tuple[UUID, ...], ...] = ()
    target_slots: tuple[str, ...] = ()
    locked_item_ids: tuple[UUID, ...] = ()
    excluded_item_ids: tuple[UUID, ...] = ()
    requested_season: str | None = None
    temperature_context: str | None = None
    environment_context: str | None = None


def collect_previous_outfit_signatures(
    history: list[ConversationHistoryEntry],
) -> tuple[tuple[UUID, ...], ...]:
    """Return every distinct generated outfit signature from conversation history."""
    signatures: list[tuple[UUID, ...]] = []
    seen: set[frozenset[UUID]] = set()
    for entry in history:
        if not entry.outfit_generated or not entry.generated_outfit_item_ids:
            continue
        signature = frozenset(entry.generated_outfit_item_ids)
        if signature in seen:
            continue
        seen.add(signature)
        signatures.append(tuple(entry.generated_outfit_item_ids))
    return tuple(signatures)


def last_generated_outfit_item_ids(
    history: list[ConversationHistoryEntry],
) -> tuple[UUID, ...] | None:
    """Return item IDs from the most recent generated outfit in history."""
    for entry in reversed(history):
        if entry.outfit_generated and entry.generated_outfit_item_ids:
            return tuple(entry.generated_outfit_item_ids)
    return None


def _phrase_to_slot(phrase: str) -> str | None:
    lowered = phrase.strip().lower()
    if not lowered:
        return None
    for token, slot in _SLOT_PHRASES:
        if token in lowered:
            return slot
    return None


def _extract_target_slots(message: str) -> tuple[str, ...]:
    """Detect when the user wants to change only specific outfit slots."""
    slots: list[str] = []
    normalized = message.strip().lower()

    for pattern in (
        _CHANGE_ONLY_PATTERN,
        _CHANGE_ONLY_HE_PATTERN,
        _SLOT_TARGET_HE_PATTERN,
        _KEEP_EXCEPT_PATTERN,
        _SLOT_TARGET_PATTERN,
        _REMOVE_SLOT_PATTERN,
        _REMOVE_SLOT_HE_PATTERN,
        _DIFFERENT_SLOT_PATTERN,
        _PREFER_DIFFERENT_PATTERN,
    ):
        match = pattern.search(message)
        if not match:
            continue
        for part in re.split(r"\s*(?:,|/|&|\band\b|\bplus\b)\s*", match.group(1)):
            slot = _phrase_to_slot(part)
            if slot is not None and slot not in slots:
                slots.append(slot)

    mentions_slot_change = bool(
        re.search(r"\b(?:swap|change|replace|different|another|other|better)\b", normalized)
        or re.search(r"\b(?:remove|drop|without|no)\b", normalized)
        or "תחליפ" in normalized
        or "החליפ" in normalized
        or "בלי" in normalized
        or "ללא" in normalized
        or "עקבים" in normalized
    )
    for token, slot in _SLOT_PHRASES:
        if re.search(rf"\bdifferent\s+(?:pair\s+of\s+)?(?:the\s+)?{re.escape(token)}\b", normalized):
            if slot not in slots:
                slots.append(slot)
        if re.search(rf"\b(?:another|other|better)\s+(?:pair\s+of\s+)?(?:the\s+)?{re.escape(token)}\b", normalized):
            if slot not in slots:
                slots.append(slot)
        if mentions_slot_change and re.search(rf"\b{re.escape(token)}\b", normalized):
            if slot not in slots:
                slots.append(slot)

    return tuple(slots)


def _derive_locked_item_ids(
    base_item_ids: tuple[UUID, ...],
    target_slots: tuple[str, ...],
    *,
    items_by_id: dict[UUID, WardrobeItemContext],
) -> tuple[UUID, ...]:
    """Lock every piece outside the slots the user asked to change."""
    if not target_slots:
        return ()
    target = set(target_slots)
    locked: list[UUID] = []
    for item_id in base_item_ids:
        item = items_by_id.get(item_id)
        if item is None:
            continue
        slot = _slot_for_item(item)
        if slot not in target:
            locked.append(item_id)
    return tuple(locked)


def _derive_replaced_item_ids(
    base_item_ids: tuple[UUID, ...],
    target_slots: tuple[str, ...],
    *,
    items_by_id: dict[UUID, WardrobeItemContext],
) -> tuple[UUID, ...]:
    """Return item IDs currently filling the slots the user asked to change."""
    if not target_slots:
        return ()
    target = set(target_slots)
    replaced: list[UUID] = []
    for item_id in base_item_ids:
        item = items_by_id.get(item_id)
        if item is None:
            continue
        slot = _slot_for_item(item)
        if slot in target:
            replaced.append(item_id)
    return tuple(replaced)


def _slot_for_item(item: WardrobeItemContext) -> str:
    """Resolve a refinement slot from authoritative garment metadata first."""
    from app.ai.recommendation.engine_buckets import engine_bucket, slot_for_bucket

    bucket = engine_bucket(item.category, item.name, metadata=item.fashion_metadata)
    return slot_for_bucket(bucket, category=item.category)


_CONTEXTUAL_SLOT_FRAGMENTS: dict[str, str] = {
    "חולצה": "top",
    "החולצה": "top",
    "עליון": "top",
    "העליון": "top",
    "top": "top",
    "shirt": "top",
    "blouse": "top",
    "ז'קט": "outerwear",
    "הז'קט": "outerwear",
    "זקט": "outerwear",
    "jacket": "outerwear",
    "תיק": "bag",
    "התיק": "bag",
    "bag": "bag",
}


def contextual_slot_fragment(message: str) -> str | None:
    """Bare slot noun used as a follow-up when an outfit is already active."""
    text = (message or "").strip().lower()
    text = re.sub(r"[\s.!?]+$", "", text)
    text = re.sub(r"\s+(?:אחרת|אחר|please|pls)$", "", text, flags=re.I)
    return _CONTEXTUAL_SLOT_FRAGMENTS.get(text)


def _match_refinement_kinds(message: str) -> tuple[str, ...]:
    normalized = message.strip()
    if not normalized:
        return ()
    kinds: list[str] = []
    for pattern, kind in _REFINEMENT_PATTERNS:
        if pattern.search(normalized):
            kinds.append(kind)
    return tuple(dict.fromkeys(kinds))


_HOT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:hot|warm|heat|summer|humid)\b", re.I),
    re.compile(r"חם|חמה|קיץ|בקיץ|לחות"),
)
_COLD_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:cold|chilly|winter|cool evening|evening will be cold)\b", re.I),
    re.compile(r"קר|קרה|חורף|בחורף"),
)
_OUTDOOR_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:outside|outdoors|outdoor|walking|walk a lot|on my feet)\b", re.I),
    re.compile(r"בחוץ|בחוץ הרבה|אהיה הרבה בחוץ|אלך הרבה|הרבה הליכה"),
)
_RAIN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:rain|rainy|wet|storm|stormy)\b", re.I),
    re.compile(r"גשם|גשום|רטוב|סערה"),
)
_NEGATED_WEATHER = re.compile(
    r"\b(?:not|won't|wont|isn't|isnt|no)\s+(?:be\s+)?(?:hot|warm|cold|chilly|rainy|wet)\b|"
    r"לא\s+(?:יהיה\s+)?(?:חם|חמה|קר|קרה|גשום|רטוב)",
    re.I,
)
_EXPLICIT_SEASON_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsummer\b", re.I), "summer"),
    (re.compile(r"\bwinter\b", re.I), "winter"),
    (re.compile(r"\b(?:spring)\b", re.I), "spring"),
    (re.compile(r"\b(?:autumn|fall)\b", re.I), "autumn"),
    (re.compile(r"קיץ|בקיץ"), "summer"),
    (re.compile(r"חורף|בחורף"), "winter"),
    (re.compile(r"אביב"), "spring"),
    (re.compile(r"סתיו"), "autumn"),
)
_TEMPERATURE_SEASON_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:hot|warm)\b", re.I), "summer"),
    (re.compile(r"\b(?:cold|chilly)\b", re.I), "winter"),
    (re.compile(r"חם|חמה"), "summer"),
    (re.compile(r"קר|קרה"), "winter"),
)


def parse_outfit_context_refinement(message: str) -> tuple[str | None, str | None, str | None]:
    """Extract season/temperature/environment added after an outfit exists."""
    text = (message or "").strip()
    if not text:
        return None, None, None
    negated = bool(_NEGATED_WEATHER.search(text))
    season = None
    for pattern, value in _EXPLICIT_SEASON_PATTERNS:
        if pattern.search(text):
            season = value
            break
    if season is None and not negated:
        for pattern, value in _TEMPERATURE_SEASON_PATTERNS:
            if pattern.search(text):
                season = value
                break
    temperature = None
    if not negated and any(pattern.search(text) for pattern in _HOT_PATTERNS):
        temperature = "hot"
    elif not negated and any(pattern.search(text) for pattern in _COLD_PATTERNS):
        temperature = "cold"
    environment = None
    if not negated and any(pattern.search(text) for pattern in _RAIN_PATTERNS):
        environment = "rain"
    elif any(pattern.search(text) for pattern in _OUTDOOR_PATTERNS):
        environment = "outdoor"
    return season, temperature, environment


def is_outfit_refinement_request(message: str) -> bool:
    """Return True when the user is refining a previously suggested outfit."""
    season, temperature, environment = parse_outfit_context_refinement(message)
    return (
        bool(_match_refinement_kinds(message))
        or bool(_extract_target_slots(message))
        or bool(season or temperature or environment)
    )


def parse_outfit_refinement(
    message: str,
    *,
    history: list[ConversationHistoryEntry],
    wardrobe_items: list[WardrobeItemContext] | None = None,
    fallback_item_ids: tuple[UUID, ...] | None = None,
) -> OutfitRefinementContext | None:
    """Build refinement context when the user is iterating on a recent outfit."""
    base_ids = last_generated_outfit_item_ids(history) or fallback_item_ids
    if base_ids is None:
        return None
    normalized = message.strip()
    if not normalized:
        return None

    matched_kinds = _match_refinement_kinds(normalized)
    target_slots = _extract_target_slots(normalized)
    requested_season, temperature_context, environment_context = parse_outfit_context_refinement(normalized)
    fragment_slot = contextual_slot_fragment(normalized)
    if fragment_slot and fragment_slot not in target_slots:
        target_slots = (*target_slots, fragment_slot)
    if temperature_context in {"hot", "cold"} and "outerwear" not in target_slots:
        target_slots = (*target_slots, "outerwear")
    if environment_context == "rain" and "outerwear" not in target_slots:
        target_slots = (*target_slots, "outerwear")
    if environment_context in {"outdoor", "rain"} and "shoes" not in target_slots:
        target_slots = (*target_slots, "shoes")
    if (requested_season or temperature_context or environment_context) and "context" not in matched_kinds:
        matched_kinds = (*matched_kinds, "context")
    if not matched_kinds and not target_slots and is_outfit_generation_request(normalized):
        matched_kinds = ("different",)
    if not matched_kinds and not target_slots:
        return None

    primary_kind = matched_kinds[0] if matched_kinds else "swap"
    excluded_colors: tuple[str, ...] = ()
    if "remove_black" in matched_kinds:
        excluded_colors = ("black",)

    items_by_id = {item.id: item for item in wardrobe_items or []}
    locked_item_ids = _derive_locked_item_ids(
        base_ids,
        target_slots,
        items_by_id=items_by_id,
    )
    excluded_item_ids = _derive_replaced_item_ids(
        base_ids,
        target_slots,
        items_by_id=items_by_id,
    )
    if temperature_context == "cold":
        excluded_item_ids = ()
    slot_specific = bool(target_slots)
    require_different = not slot_specific and primary_kind in {
        "different",
        "swap",
        "bold",
        "colorful",
    }

    rejected = list(collect_previous_outfit_signatures(history))
    if base_ids:
        base_set = frozenset(base_ids)
        if all(frozenset(signature) != base_set for signature in rejected):
            rejected.insert(0, tuple(base_ids))

    return OutfitRefinementContext(
        base_item_ids=base_ids,
        refinement_kind=primary_kind,
        increase_boldness=any(kind in matched_kinds for kind in ("bold", "colorful", "different")),
        increase_color="colorful" in matched_kinds,
        increase_elegance="elegant" in matched_kinds,
        increase_casual="casual" in matched_kinds,
        excluded_colors=excluded_colors,
        require_different_outfit=require_different,
        rejected_signatures=tuple(rejected),
        target_slots=target_slots,
        locked_item_ids=locked_item_ids,
        excluded_item_ids=excluded_item_ids,
        requested_season=requested_season,
        temperature_context=temperature_context,
        environment_context=environment_context,
    )


def refinement_score_adjustment(
    item_ids: tuple[UUID, ...],
    *,
    refinement: OutfitRefinementContext | None,
) -> float:
    """Return a score bonus/penalty relative to the outfit being refined."""
    if refinement is None:
        return 0.0
    candidate = frozenset(item_ids)
    for rejected in refinement.rejected_signatures:
        if candidate == frozenset(rejected):
            return -14.0

    if refinement.locked_item_ids:
        locked = frozenset(refinement.locked_item_ids)
        if not locked.issubset(candidate):
            return -20.0
        if refinement.target_slots:
            replaced_items = frozenset(refinement.base_item_ids) - locked
            if replaced_items and replaced_items.issubset(candidate):
                # Still wearing the exact pieces the user asked to change.
                return -16.0
            if replaced_items and replaced_items.isdisjoint(candidate):
                return 2.0
            return 1.5

    base = frozenset(refinement.base_item_ids)
    if candidate == base:
        return -12.0 if refinement.require_different_outfit else 0.0

    if refinement.target_slots:
        if not base.issubset(candidate) and not refinement.locked_item_ids:
            removed = base - candidate
            if removed:
                return -16.0
        return 0.8

    overlap = len(base.intersection(candidate))
    if overlap == 0:
        return 1.8
    ratio = overlap / max(len(base), len(candidate))
    adjustment = 1.2 - (ratio * 4.5)
    if refinement.increase_color and overlap >= len(base) - 1:
        adjustment -= 1.5
    return round(adjustment, 3)
