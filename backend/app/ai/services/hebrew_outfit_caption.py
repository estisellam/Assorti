"""Hebrew outfit captions that do not depend on Llama generating Hebrew."""

from __future__ import annotations

import re

_GIBBERISH_MARKERS = (
    "בלנית",
    "הןם",
    "׳הןם",
    "בלנ",
)

_HEBREW_RANGE = re.compile(r"[\u0590-\u05ff]")


def has_hebrew_script(text: str) -> bool:
    """Return True when the text contains Hebrew letters."""
    return bool(_HEBREW_RANGE.search(text or ""))


def is_garbled_hebrew(text: str) -> bool:
    """Detect broken Hebrew tokens that should never be shown or stored."""
    stripped = (text or "").strip()
    if not stripped:
        return False
    if any(marker in stripped for marker in _GIBBERISH_MARKERS):
        return True
    words = [word.strip(".,!?\"'׳") for word in stripped.split() if word.strip(".,!?\"'׳")]
    if len(words) >= 3:
        counts: dict[str, int] = {}
        for word in words:
            counts[word] = counts.get(word, 0) + 1
        if any(count >= 3 for count in counts.values()):
            return True
    collapsed = re.sub(r"\s+", "", stripped)
    for index in range(max(0, len(collapsed) - 5)):
        gram = collapsed[index : index + 3]
        if len(set(gram)) == 1:
            continue
        if collapsed.count(gram) >= 4:
            return True
    hebrew_words = [
        word for word in words if _HEBREW_RANGE.search(word) and len(word) >= 4
    ]
    vowel_letters = set("אהוי")
    consonant_only = [
        word for word in hebrew_words if not (set(word) & vowel_letters)
    ]
    if len(consonant_only) >= 2:
        return True
    _SHORT_FUNCTION = {
        "על", "אם", "לא", "כי", "גם", "או", "זה", "של", "מה", "מי",
        "כן", "עם", "את", "כל", "רק", "לי", "לו", "לה", "בו", "בה", "אל", "מן",
    }
    two_letter = [
        word
        for word in words
        if _HEBREW_RANGE.search(word) and len(word) == 2 and word not in _SHORT_FUNCTION
    ]
    if (
        len(two_letter) >= 2
        and len(words) >= 4
        and (len(two_letter) / len(words)) >= 0.15
    ):
        return True
    return False


_OCCASION_HEBREW: dict[str, str] = {
    "wedding": "חתונה",
    "friends wedding": "חתונת חברים",
    "friend's wedding": "חתונת חברים",
    "freinds wedding": "חתונת חברים",
    "work": "עבודה",
    "office": "משרד",
    "party": "מסיבה",
    "dinner": "ערב",
    "evening": "ערב",
    "tonight": "ערב",
    "girls night": "מסיבת בנות",
    "girls_night": "מסיבת בנות",
    "casual": "יום יום",
    "formal": "אירוע רשמי",
    "date": "דייט",
}


def _normalize_locale(locale: str | None) -> str:
    normalized = (locale or "").strip().lower().replace("_", "-")
    if normalized.startswith("he"):
        return "he"
    if normalized.startswith("en"):
        return "en"
    return normalized or "en"


def localize_occasion(occasion: str | None, *, locale: str | None) -> str:
    """Return a display occasion in the reply language."""
    raw = (occasion or "").replace("_", " ").strip()
    if not raw:
        return ""
    key = raw.lower()
    if _normalize_locale(locale) == "he":
        return _OCCASION_HEBREW.get(key, raw)
    return raw


def join_hebrew_item_names(names: list[str]) -> str:
    """Join garment names with Hebrew conjunctions."""
    cleaned = [name.strip() for name in names if name.strip()]
    if not cleaned:
        return ""
    if len(cleaned) == 1:
        return cleaned[0]
    if len(cleaned) == 2:
        return f"{cleaned[0]} ו{cleaned[1]}"
    return f"{', '.join(cleaned[:-1])} ו{cleaned[-1]}"


def join_english_item_names(names: list[str]) -> str:
    """Join garment names into a fluent English phrase."""
    cleaned = [name.strip() for name in names if name.strip()]
    if not cleaned:
        return ""
    if len(cleaned) == 1:
        return f"the {cleaned[0]}"
    if len(cleaned) == 2:
        return f"the {cleaned[0]} paired with the {cleaned[1]}"
    lead = ", ".join(f"the {name}" for name in cleaned[:-1])
    return f"{lead} and the {cleaned[-1]}"


def build_hebrew_outfit_caption(
    locked_outfit_items: tuple[dict[str, str], ...],
    *,
    occasion: str | None = None,
) -> str:
    """Build a natural Hebrew look introduction from selected item names."""
    names = [item.get("name", "").strip() for item in locked_outfit_items if item.get("name")]
    joined = join_hebrew_item_names(names)
    occasion_label = localize_occasion(occasion, locale="he")
    occasion_note = f" ל{occasion_label}" if occasion_label else ""
    if joined:
        return (
            f"בחרתי עבורך לוק מושלם מהארון{occasion_note}: "
            f"שילוב אלגנטי עם {joined}. מה דעתך?"
        )
    return "הנה לוק שבחרתי במיוחד עבורך מהארון: שילוב מושלם לאירוע. מה דעתך?"


def _english_caption_name(item: dict[str, str]) -> str:
    name = (item.get("name") or "").strip()
    if name and not _HEBREW_RANGE.search(name):
        return name
    color = (item.get("color") or "").strip()
    category = (item.get("category") or "piece").strip()
    return " ".join(part for part in (color, category) if part)


def build_english_outfit_caption(
    locked_outfit_items: tuple[dict[str, str], ...],
    *,
    occasion: str | None = None,
) -> str:
    """Build a fluent English look introduction from selected item names."""
    names = [
        _english_caption_name(item)
        for item in locked_outfit_items
        if item.get("name") or item.get("color")
    ]
    joined = join_english_item_names(names)
    occasion_label = localize_occasion(occasion, locale="en")
    occasion_note = f" for the {occasion_label}" if occasion_label else ""
    if joined:
        return (
            f"I've curated a stunning look{occasion_note} featuring {joined}. "
            "How do you like this combination?"
        )
    return "I've curated a look from your wardrobe. How do you like this combination?"


def build_outfit_caption(
    locked_outfit_items: tuple[dict[str, str], ...],
    *,
    occasion: str | None = None,
    locale: str | None = None,
) -> str:
    """Build a caption in the user's language."""
    if _normalize_locale(locale) == "he":
        return build_hebrew_outfit_caption(locked_outfit_items, occasion=occasion)
    return build_english_outfit_caption(locked_outfit_items, occasion=occasion)


def should_replace_outfit_caption(message: str, *, locale: str | None) -> bool:
    """Replace LLM captions that are empty, garbled, or in the wrong language."""
    if not (message or "").strip():
        return True
    if is_garbled_hebrew(message):
        return True
    language = _normalize_locale(locale)
    if language == "en":
        return has_hebrew_script(message)
    if language == "he":
        return True
    return has_hebrew_script(message)
