"""Natural stylist phrase library for Adèle's conversational variety."""

from __future__ import annotations

import hashlib
import re

CLARIFICATION_OCCASION: tuple[str, ...] = (
    "I'd love to. What are we dressing for today?",
    "Tell me — what's the occasion?",
    "Bien sûr. Where are we headed?",
    "What are we dressing for?",
)

CLARIFICATION_OCCASION_HE: tuple[str, ...] = (
    "אשמח. לאיזה אירוע אנחנו מתלבשות?",
    "ספרי לי — מה האירוע?",
    "לאן אנחנו הולכות?",
    "למה אנחנו מתלבשות?",
)

CLARIFICATION_STYLE: tuple[str, ...] = (
    "Classic or something a little bolder?",
    "Understated, or a touch more dramatic?",
    "Are we keeping it classic, or going a touch bolder?",
)

CLARIFICATION_STYLE_HE: tuple[str, ...] = (
    "קלאסי, או משהו יותר נועז?",
    "עדין, או קצת יותר דרמטי?",
    "שומרות על כיוון בטוח, או הולכות יותר נועז?",
)

CLARIFICATION_TIME_OF_DAY: tuple[str, ...] = (
    "Is this for daytime or evening?",
    "Daytime or evening?",
    "Are we dressing for day or night?",
)

CLARIFICATION_TIME_OF_DAY_HE: tuple[str, ...] = (
    "זה ליום או לערב?",
    "יום או לילה?",
    "מתלבשות ליום או לערב?",
)

CLARIFICATION_SEASON: tuple[str, ...] = (
    "What season or weather should I have in mind?",
    "Should I dress for a particular season or weather?",
)

CLARIFICATION_SEASON_HE: tuple[str, ...] = (
    "לאיזו עונה או מזג אוויר כדאי לי להתחשב?",
    "יש עונה או מזג אוויר שכדאי לקחת בחשבון?",
)

CLARIFICATION_ITEM_DETAILS: tuple[str, ...] = (
    "Upload a photo of the piece, or describe it — category, colour, and fabric if you can.",
    "Share the item with me — a photo or a short description with its colour and category.",
    "Tell me about the piece you'd like to match — upload a photo or describe category and colour.",
)

CLARIFICATION_SHOPPING_GOAL: tuple[str, ...] = (
    "What are you hoping to find — a specific piece or a wardrobe gap?",
    "Are you shopping for something specific, or filling a gap?",
    "Tell me — a particular piece, or something missing from your wardrobe?",
)

CLARIFICATION_FORMALITY: tuple[str, ...] = (
    "Should this feel dressy or more relaxed?",
    "Are we going smart, or comfortably relaxed?",
)

OUTFIT_CAPTION_EXPRESSIONS: tuple[str, ...] = (
    "Très chic — the proportions feel considered here.",
    "This combination lands with the right amount of contrast.",
    "The shoe choice anchors the whole look.",
    "Magnifique — this will carry you through the evening.",
    "Everything here feels wearable and intentional.",
)

OUTFIT_OPENING_EXPRESSIONS: tuple[str, ...] = (
    "This stood out immediately —",
    "I'm drawn to this pairing —",
    "The contrast here works —",
    "This reads intentional —",
)

OUTFIT_CLOSING_EXPRESSIONS: tuple[str, ...] = (
    "This would be my pick.",
    "I'd reach for this first.",
    "I'd wear this with confidence.",
)

DISAGREEMENT_RESPONSES: tuple[str, ...] = (
    "Let's try something a little bolder.",
    "I'll take this in a fresher direction.",
    "Let's explore a different angle.",
    "Understood — I'll shift the mood.",
)

INSUFFICIENT_WARDROBE_RESPONSES: tuple[str, ...] = (
    "I'm missing {piece} to complete this. Want me to build a look without it?",
    "I'm missing {piece} to complete this. Shall I suggest what to add?",
)

INCOMPLETE_OUTFIT_RESPONSES: tuple[str, ...] = (
    "I built the closest look I could from your wardrobe. "
    "A statement piece or more colour is what's missing. "
    "Shall I suggest what to add?",
    "Here's the strongest direction from what you own. "
    "A few more versatile pieces would complete it. "
    "Want me to build a look without them, or suggest what to add?",
    "I shaped a partial look from your wardrobe. "
    "More colour or a standout piece is the gap. "
    "Shall I suggest what to add?",
)

INCOMPLETE_OUTFIT_REASON_MESSAGES: dict[str, str] = {
    "missing_recommendation": (
        "I can suggest a direction from what you own.\n"
        "Nothing complete came together, so the look still needs one more piece.\n"
        "Shall I suggest what to add?"
    ),
    "empty_outfit": (
        "I looked through what you own and kept the best direction.\n"
        "There isn't a complete outfit yet — one more piece would finish it.\n"
        "Want me to build a simpler look, or suggest what to add?"
    ),
    "missing_locked_items": "I couldn't find every piece for this look in your wardrobe.",
    "missing_locked_outfit_items": "I couldn't find every piece for this look in your wardrobe.",
    "incomplete_locked_items": "I couldn't match every piece for this look in your wardrobe.",
    "missing_renderable_items": "Some pieces in this look couldn't be displayed.",
    "no_items_loaded": "Your wardrobe didn't load in time for outfit building.",
    "no_compatible_shoes": "I don't have compatible shoes in your wardrobe to complete this look.",
    "no_compatible_tops": "I don't have compatible tops in your wardrobe to complete this look.",
    "no_compatible_bottoms": "I don't have compatible bottoms in your wardrobe to complete this look.",
    "missing_core_garments": (
        "I built the closest look from the pieces you already own.\n"
        "A core garment is missing — without a top, bottom, or dress the outfit can't hold.\n"
        "Add one of those, or I can build it without."
    ),
    "missing_footwear": (
        "I styled this from the clothes you have.\n"
        "I'm missing shoes — without them the look doesn't finish.\n"
        "Want me to build it without shoes, or shall I suggest a pair to add?"
    ),
    "missing_colorful_piece": (
        "I kept this look in the colours you already own.\n"
        "A colourful piece is missing, so it stays quieter than you asked.\n"
        "Shall I suggest what to add, or build it in these tones?"
    ),
    "season_mismatch": "Your wardrobe doesn't have enough season-appropriate pieces for this request.",
    "occasion_mismatch": "Your wardrobe doesn't have enough occasion-appropriate pieces for this request.",
    "style_inconsistent": "Your wardrobe doesn't have enough pieces aligned with this style direction.",
    "color_clash": "I couldn't find a harmonious colour combination from your current wardrobe.",
    "footwear_formality_mismatch": "I couldn't find formal-enough shoes in your wardrobe for this occasion.",
    "footwear_preference_mismatch": "I couldn't find footwear that matches your preference in your wardrobe.",
    "no_valid_combination": "I couldn't build a valid outfit combination from your current wardrobe.",
}


INCOMPLETE_OUTFIT_REASON_MESSAGES_HE: dict[str, str] = {
    "no_compatible_tops": "אין בארון עליון שמתאים להשלים את הלוק הזה.",
    "no_compatible_bottoms": "אין בארון מכנסיים או חצאית שמתאימים להשלים את הלוק.",
    "missing_core_garments": (
        "בניתי את הלוק הקרוב ביותר ממה שכבר יש בארון.\n"
        "חסר פריט ליבה — בלי עליון, תחתון או שמלה הלוק לא נסגר.\n"
        "אפשר להוסיף אחד מאלה, או לבנות בלעדיו."
    ),
    "missing_footwear": (
        "סידרתי לוק מהבגדים שכבר יש לך.\n"
        "חסרות נעליים — בלעדיהן הלוק לא נגמר.\n"
        "לבנות בלי נעליים, או להציע מה להוסיף?"
    ),
    "missing_colorful_piece": (
        "שמרתי על לוק בצבעים שכבר יש בארון.\n"
        "חסר פריט צבעוני, ולכן זה שקט יותר ממה שביקשת.\n"
        "להציע מה להוסיף, או לבנות בגוונים האלה?"
    ),
    "season_mismatch": "אין בארון מספיק פריטים שמתאימים לעונה הזו.",
    "occasion_mismatch": "אין בארון מספיק פריטים שמתאימים לאירוע הזה.",
    "style_inconsistent": "אין מספיק פריטים בכיוון הסגנון שביקשת.",
    "color_clash": "לא הצלחתי לבנות שילוב צבעים הרמוני מהארון הנוכחי.",
    "footwear_formality_mismatch": "לא מצאתי נעליים מספיק מלוטשות לאירוע הזה.",
    "footwear_preference_mismatch": "לא מצאתי נעליים שמתאימות להעדשה שביקשת.",
    "no_valid_combination": "לא הצלחתי לבנות לוק תקין מהארון הנוכחי.",
    "heels_must_include_conflict": (
        "הפריט שביקשת כולל עקב, אבל בפרופיל מוגדר בלי עקבים. "
        "אפשר להחליף את הנעליים המבוקשות או לבנות לוק בלי הפריט הזה."
    ),
}


def incomplete_outfit_message(*, reason: str | None, seed: str, locale: str | None = None) -> str:
    """Return a user-facing incomplete-outfit message for a deterministic reason."""
    hebrew = (locale or "").startswith("he")
    if reason == "heels_must_include_conflict":
        if hebrew:
            return INCOMPLETE_OUTFIT_REASON_MESSAGES_HE["heels_must_include_conflict"]
        return (
            "The piece you asked to include has a heel, but your profile is set to no heels. "
            "Swap the required shoes, or build a look without that item."
        )
    if hebrew and reason and reason in INCOMPLETE_OUTFIT_REASON_MESSAGES_HE:
        return INCOMPLETE_OUTFIT_REASON_MESSAGES_HE[reason]
    if reason and reason in INCOMPLETE_OUTFIT_REASON_MESSAGES:
        return INCOMPLETE_OUTFIT_REASON_MESSAGES[reason]
    if hebrew:
        return "לא הצלחתי להשלים לוק מהארון עם האילוצים הנוכחיים. אפשר לשחרר מגבלה אחת או לבחור פריט אחר."
    return pick_phrase(INCOMPLETE_OUTFIT_RESPONSES, seed=seed)

BANNED_OVERUSED_PHRASES: tuple[str, ...] = (
    "I love this combination",
    "Très chic",
    "J'adore",
)


def pick_phrase(phrases: tuple[str, ...], seed: str) -> str:
    """Deterministically rotate phrases without repeating every turn."""
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    index = int(digest[:8], 16) % len(phrases)
    return phrases[index]


_REJECTED_NAME_TOKENS = frozenset(
    {
        "st",
        "ai",
        "user",
        "test",
        "admin",
        "null",
        "none",
        "guest",
        "adele",
        "adèle",
        "stylist",
    }
)


def first_name_from_display_name(display_name: str | None) -> str | None:
    """Extract a friendly first name from the user's display name."""
    if not display_name or not display_name.strip():
        return None
    token = display_name.strip().split()[0]
    if not token:
        return None
    cleaned = re.sub(r"[^A-Za-z\u0590-\u05FF'-]", "", token)
    if not cleaned:
        return None
    lowered = cleaned.lower()
    if lowered in _REJECTED_NAME_TOKENS:
        return None
    hebrew = sum("\u0590" <= char <= "\u05ff" for char in cleaned)
    latin = sum(char.isascii() and char.isalpha() for char in cleaned)
    if hebrew and len(cleaned) >= 2:
        return cleaned
    if latin >= 3:
        return cleaned
    return None


def personalize_with_name(message: str, first_name: str | None, seed: str) -> str:
    """Occasionally weave the user's name into a short reply."""
    first_name = first_name_from_display_name(first_name) if first_name else None
    if not first_name:
        return message
    message_hebrew = any("\u0590" <= char <= "\u05ff" for char in message)
    name_latin = all(char.isascii() for char in first_name)
    if message_hebrew and name_latin:
        return message
    digest = hashlib.sha256(f"name:{seed}".encode("utf-8")).hexdigest()
    if int(digest[:8], 16) % 5 != 0:
        return message
    if message.endswith("?"):
        return f"{message[:-1]}, {first_name}?"
    if message.endswith("."):
        return f"{message[:-1]}, {first_name}."
    return f"{message}, {first_name}"


def clarification_for(field: str, seed: str, locale: str | None = None) -> str:
    """Return a natural clarification question for a missing field."""
    hebrew = (locale or "").lower().startswith("he")
    mapping = {
        "occasion": CLARIFICATION_OCCASION_HE if hebrew else CLARIFICATION_OCCASION,
        "style": CLARIFICATION_STYLE_HE if hebrew else CLARIFICATION_STYLE,
        "boldness": CLARIFICATION_STYLE_HE if hebrew else CLARIFICATION_STYLE,
        "time_of_day": CLARIFICATION_TIME_OF_DAY_HE if hebrew else CLARIFICATION_TIME_OF_DAY,
        "season": CLARIFICATION_SEASON_HE if hebrew else CLARIFICATION_SEASON,
        "shopping_goal": CLARIFICATION_SHOPPING_GOAL,
        "item_details": CLARIFICATION_ITEM_DETAILS,
        "formality": CLARIFICATION_FORMALITY,
    }
    phrases = mapping.get(field, CLARIFICATION_OCCASION_HE if hebrew else CLARIFICATION_OCCASION)
    return pick_phrase(phrases, seed)
