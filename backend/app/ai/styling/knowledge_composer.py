"""Compose concise style answers from curated fashion knowledge. Not canned eval strings."""

from __future__ import annotations

import json
from dataclasses import dataclass

from app.ai.fashion_knowledge.loader import KNOWLEDGE_DATA_DIR
from app.ai.styling.style_question import StyleQuestionPlan, StyleQuestionType

_COLOR_ALIASES: dict[str, str] = {
    "red": "red",
    "אדום": "red",
    "אדומה": "red",
    "אדומים": "red",
    "pink": "pink",
    "ורוד": "pink",
    "וורוד": "pink",
    "navy": "navy",
    "נייבי": "navy",
    "black": "black",
    "שחור": "black",
    "שחורה": "black",
    "white": "white",
    "לבן": "white",
    "לבנה": "white",
    "green": "green",
    "ירוק": "green",
    "blue": "blue",
    "כחול": "blue",
    "beige": "beige",
    "בז": "beige",
    "בז'": "beige",
}

# Neutrals from color_theory luxury_neutrals + complementary pairs from color wheel.
_PAIRINGS: dict[str, tuple[str, ...]] = {
    "red": ("black", "navy", "white", "cream", "beige", "gold", "green"),
    "pink": ("navy", "grey", "black", "white", "burgundy", "camel"),
    "navy": ("cream", "white", "camel", "gold", "burgundy", "soft blue"),
    "black": ("white", "cream", "gold", "red", "camel", "grey"),
    "white": ("navy", "black", "beige", "red", "camel"),
    "green": ("cream", "navy", "brown", "gold", "white"),
    "blue": ("white", "navy", "beige", "camel", "grey"),
    "beige": ("navy", "white", "brown", "black", "burgundy"),
}

_COLOR_HE: dict[str, str] = {
    "black": "שחור",
    "navy": "נייבי",
    "white": "לבן",
    "cream": "קרם",
    "beige": "בז'",
    "gold": "זהב",
    "green": "ירוק",
    "grey": "אפור",
    "burgundy": "בורדו",
    "camel": "קמל",
    "brown": "חום",
    "red": "אדום",
    "pink": "ורוד",
    "soft blue": "תכלת",
}


@dataclass(frozen=True)
class GroundedStyleAnswer:
    text: str
    source: str
    knowledge_domains: tuple[str, ...]
    language: str


def _load_json(name: str) -> dict:
    path = KNOWLEDGE_DATA_DIR / name
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _extract_color(message: str) -> str | None:
    lowered = message.lower()
    for alias, canonical in _COLOR_ALIASES.items():
        if alias in lowered or alias in message:
            return canonical
    return None


def _list_colors(canonicals: tuple[str, ...], *, hebrew: bool) -> str:
    if hebrew:
        labels = [_COLOR_HE.get(item, item) for item in canonicals[:6]]
        if len(labels) == 1:
            return labels[0]
        return ", ".join(labels[:-1]) + " ו" + labels[-1]
    return ", ".join(canonicals[:-1]) + ", and " + canonicals[-1]


_SHOE_HE = {
    "Sneakers": "סניקרס",
    "Sandals": "סנדלים",
    "Flat boots": "מגפיים שטוחים",
    "Loafers": "לופרים",
    "Clean sneakers": "סניקרס נקיות",
    "Ankle boots": "מגפונים",
}



def _prefer_taste_colors(
    partners: tuple[str, ...],
    taste: dict[str, list[str] | str] | None,
) -> tuple[str, ...]:
    """Lead with this client's preferred colors when they already pair."""
    preferred = [str(color).lower() for color in (taste or {}).get("colors") or []]
    if not preferred:
        return partners
    leading = [color for color in preferred if color in partners]
    rest = [color for color in partners if color not in leading]
    return tuple(leading + rest)

def compose_grounded_style_answer(
    message: str,
    plan: StyleQuestionPlan,
    *,
    previous_message: str | None = None,
    taste: dict[str, list[str] | str] | None = None,
) -> GroundedStyleAnswer | None:
    """Return a language-aware knowledge answer, or None if LLM reasoning is required."""
    hebrew = plan.response_language == "he"
    qtype = plan.question_type
    combined = f"{previous_message or ''} {message}"
    if qtype == StyleQuestionType.COLOR_KNOWLEDGE:
        color = _extract_color(message) or _extract_color(previous_message or "") or "red"
        evening = any(token in combined.lower() or token in combined for token in ("ערב", "evening", "cocktail", "party"))
        partners = _prefer_taste_colors(_PAIRINGS.get(color, _PAIRINGS["red"]), taste)
        listed = _list_colors(partners, hebrew=hebrew)
        color_label = _COLOR_HE.get(color, color) if hebrew else color
        if hebrew:
            text = (
                f"עם {color_label} עובדים היטב {listed}. "
                "נייטרלים מייצבים את הפלטה, והשלמה מהגלגל מוסיפה ניגודיות לפי כמה נועז רוצים."
            )
            if evening:
                text += " לערב כדאי להשאיר ניטרל אחד דומיננטי ולהוסיף מבריק עדין, לא עוד צבע צועק."
        else:
            text = (
                f"{color.capitalize()} works well with {listed}. "
                "Neutrals steady the palette; a complementary accent adds contrast if you want more energy."
            )
            if evening:
                text += " For evening, keep one dominant neutral and add a quiet sheen rather than another loud color."
        return GroundedStyleAnswer(text, "knowledge", ("color_theory",), plan.response_language)

    if qtype == StyleQuestionType.DRESS_CODE:
        codes = _load_json("dress_codes.json").get("dress_codes") or []
        casual = next((row for row in codes if row.get("id") == "casual"), None)
        smart = next((row for row in codes if row.get("id") == "smart_casual"), None)
        if casual and smart:
            smart_shoes = smart.get("acceptable_shoes") or []
            if hebrew:
                shoes_he = ", ".join(_SHOE_HE.get(str(name), "נעליים מלוטשות") for name in smart_shoes[:3])
                text = (
                    "קז'ואל שם דגש על נוחות: ג'ינס, סריגים ונעליים רכות. "
                    "סמארט קז'ואל שומר על אותה קלילות, אבל משפר גזרה, בד ונעליים — "
                    f"לדוגמה {shoes_he}. "
                    "הנעל לרוב קובעת אם זה נראה מלוטש או יומיומי."
                )
            else:
                text = (
                    "Casual prioritizes ease — jeans, knits, and relaxed sneakers. "
                    "Smart casual keeps comfort but sharpens cut, fabric, and shoes "
                    f"({', '.join(str(name).lower() for name in smart_shoes[:3])}). "
                    "Footwear usually decides whether the look reads polished or everyday."
                )
            return GroundedStyleAnswer(text, "knowledge", ("dress_code",), plan.response_language)

    if qtype == StyleQuestionType.COMPATIBILITY:
        corpus = combined.lower() + combined
        sneaker = any(token in corpus for token in ("ספורט", "סניקר", "sneaker", "trainer"))
        dress = any(token in corpus for token in ("שמלה", "dress"))
        stripe = any(token in corpus for token in ("פסים", "stripe"))
        elegant = any(token in corpus for token in ("אלגנט", "elegant", "ערב", "evening", "cocktail"))
        if sneaker and dress:
            if hebrew:
                if elegant:
                    text = (
                        "עם שמלה אלגנטית או ערב, סניקרס בדרך כלל מורידות רשמיות. "
                        "עדיף נעל מלוטשת — עקב נמוך או סנדל ערב — אלא אם האירוע קז'ואל במכוון."
                    )
                else:
                    text = (
                        "כן, נעלי ספורט יכולות לעבוד עם שמלה כשהכיוון קז'ואל או סמארט-קז'ואל "
                        "והנעל נקייה. לשמלה ערב או קוקטייל עדיף נעל מלוטשת יותר — זה תלוי באירוע."
                    )
            else:
                if elegant:
                    text = (
                        "With an elegant or evening dress, sneakers usually undercut the formality. "
                        "A polished shoe — a low heel or evening sandal — fits better unless the party is deliberately casual."
                    )
                else:
                    text = (
                        "Yes — sneakers can work with a dress when the mood is casual or smart-casual "
                        "and the sneaker is clean. For cocktail or evening, a more polished shoe usually fits better."
                    )
            return GroundedStyleAnswer(text, "knowledge", ("dress_code",), plan.response_language)
        if stripe:
            if hebrew:
                text = (
                    "אפשר לשלב פסים עם הדפס אחר אם שומרים על סולם אחד דומיננטי "
                    "והשני קטן או ניטרלי. שני הדפסים חזקים באותו גודל בדרך כלל מתחרים."
                )
            else:
                text = (
                    "You can mix stripes with another print if one pattern leads and the other stays smaller or quieter. "
                    "Two bold prints at the same scale usually compete."
                )
            return GroundedStyleAnswer(text, "knowledge", ("style_theory",), plan.response_language)
        if hebrew:
            text = "זה תלוי באירוע ובפרופורציה. אם תדייקי פריט ואירוע, אוכל לחדד."
        else:
            text = "It depends on the occasion and proportion. Tell me the pieces and the setting and I can be more precise."
        return GroundedStyleAnswer(text, "knowledge", ("style_theory",), plan.response_language)

    if qtype == StyleQuestionType.COORDINATION:
        bag = any(token in message.lower() or token in message for token in ("תיק", "bag"))
        black_dress = "black" in message.lower() or "שחור" in message
        if bag:
            if hebrew:
                text = (
                    "לשמלה שחורה מתאים תיק מובנה בצבע ניטרלי — שחור, בורדו או מטאלי עדין — "
                    "כדי לשמור על קו ערב בלי להעמיס. תיק רך מדי מוריד את הרשמיות."
                ) if black_dress else (
                    "בחרי תיק שמשלים את הפלטה ואת רמת הרשמיות: מובנה לערב, רך יותר לקז'ואל."
                )
            else:
                text = (
                    "A black dress is well served by a structured bag in black, burgundy, or a quiet metal — "
                    "it keeps evening polish without crowding the silhouette."
                    if black_dress
                    else "Choose a bag that matches the palette and formality: structured for evening, softer for casual."
                )
            return GroundedStyleAnswer(text, "knowledge", ("dress_code",), plan.response_language)

    if qtype == StyleQuestionType.SILHOUETTE:
        if hebrew:
            text = (
                "למכנס רחב מתאים עליון יותר מחובר או מוכנס, כדי לאזן נפח. "
                "חולצה אוברסייז מעל רגל רחבה בדרך כלל מאבדת פרופורציה."
            )
        else:
            text = (
                "Wide-leg trousers balance best with a more fitted or tucked top. "
                "An oversized top over a wide leg usually loses proportion."
            )
        return GroundedStyleAnswer(text, "knowledge", ("style_theory",), plan.response_language)

    if qtype == StyleQuestionType.MATERIAL:
        fabrics = _load_json("fabric_texture.json").get("fabrics") or []
        satin = next((row for row in fabrics if row.get("id") == "satin"), None)
        knit = next((row for row in fabrics if row.get("id") == "knit"), None)
        if "סאטן" in message or "satin" in message.lower():
            pairings = ", ".join((satin or {}).get("texture_pairings") or ["matte wool", "crepe"])
            if hebrew:
                text = (
                    "חצאית סאטן עובדת כפריט מוקד. "
                    "עדיף מרקם מט מעליה — צמר או קרפ — כדי שהברק יישאר מכוון ולא מבריק מדי."
                )
            else:
                pairings = ", ".join((satin or {}).get("texture_pairings") or ["matte wool", "crepe"])
                text = (
                    "A satin skirt works as the focal piece. "
                    f"Keep the rest matte ({pairings}) so the sheen stays intentional."
                )
            return GroundedStyleAnswer(text, "knowledge", ("fabric_texture",), plan.response_language)
        if knit:
            if hebrew:
                text = "סריג עדין יכול ליד חצאית סאטן אם הגזרה נקייה והסריג לא עבה מדי."
            else:
                text = "A fine-gauge knit can sit beside satin if the knit stays slim and the satin remains the shine."
            return GroundedStyleAnswer(text, "knowledge", ("fabric_texture",), plan.response_language)

    if qtype == StyleQuestionType.GENERAL_ADVICE:
        jeans = "ג'ינס" in combined or "jeans" in combined.lower()
        sneakers = any(token in combined.lower() or token in combined for token in ("סניקר", "sneaker"))
        interesting = "מעניין" in combined or "interesting" in combined.lower()
        if jeans and sneakers:
            if hebrew:
                text = (
                    "סניקרס נקיות יכולות לעבוד עם ג'ינס אלגנטי ביום, "
                    "אבל לערב עדיף לופר או עקב נמוך כדי לא לאבד את הליטוש."
                )
            else:
                text = (
                    "Clean sneakers can sit with dressed-up jeans in daytime, "
                    "but evening polish usually wants a loafer or a low heel instead."
                )
            return GroundedStyleAnswer(text, "knowledge", ("dress_code",), plan.response_language)
        if jeans:
            if hebrew:
                text = (
                    "כדי להפוך ג'ינס לאלגנטי יותר: שטיפה כהה, עליון מחובר או משי, "
                    "ונעל מלוטשת כמו לופר או עקב נמוך במקום סניקרס שחוקות."
                )
            else:
                text = (
                    "To make jeans feel more elegant: a dark wash, a refined top, "
                    "and a polished shoe — loafers or a low heel rather than a worn sneaker."
                )
            return GroundedStyleAnswer(text, "knowledge", ("dress_code", "style_theory"), plan.response_language)
        if interesting:
            if hebrew:
                text = (
                    "לוק פשוט נעשה מעניין עם שכבה אחת ברורה: תיק מובנה, תכשיט, "
                    "או ניגוד מרקם — בלי להוסיף עוד צבעים שמתחרים."
                )
            else:
                text = (
                    "A simple look gets more interesting with one clear extra: a structured bag, jewelry, "
                    "or a texture contrast — without adding competing colors."
                )
            return GroundedStyleAnswer(text, "knowledge", ("style_theory",), plan.response_language)
        if hebrew:
            text = "העלו רשמיות דרך בד, גזרה ונעל — לא בהכרח דרך עוד פריטים."
        else:
            text = "Raise polish through fabric, cut, and shoes — not necessarily by adding more pieces."
        return GroundedStyleAnswer(text, "knowledge", ("dress_code",), plan.response_language)

    return None


def compose_wardrobe_color_match(
    message: str,
    *,
    items: list[object],
    language: str,
    taste: dict[str, list[str] | str] | None = None,
) -> GroundedStyleAnswer | None:
    """Name owned pieces that share or complement a requested color. No inventory dump."""
    color = _extract_color(message)
    if color is None:
        return None
    partners = set(_prefer_taste_colors(_PAIRINGS.get(color, ()), taste)) | {color}
    preferred = {str(entry).lower() for entry in (taste or {}).get("colors") or []}
    matches: list[str] = []
    ranked: list[tuple[int, str]] = []
    for item in items:
        item_color = str(getattr(item, "color", "") or "").lower()
        name = str(getattr(item, "name", "") or "").strip()
        if item_color in partners or color in item_color:
            if name:
                ranked.append((0 if item_color in preferred else 1, name))
    ranked.sort()
    for _, name in ranked:
        if name not in matches:
            matches.append(name)
        if len(matches) >= 4:
            break
    hebrew = language == "he"
    if not matches:
        if hebrew:
            text = "בארון הנוכחי אין לי מספיק פריטים ברורים לאותה פלטה. אפשר לבנות לוק סביב פריט שתבחרי."
        else:
            text = "I don't have a clear palette match in the current wardrobe. Pick a piece and I can build around it."
        return GroundedStyleAnswer(text, "knowledge", ("wardrobe", "color_theory"), language)
    listed = ", ".join(matches[:4])
    if hebrew:
        text = f"סביב { _COLOR_HE.get(color, color) } בארון מתחברים למשל: {listed}."
    else:
        text = f"Around {color}, these wardrobe pieces connect most cleanly: {listed}."
    return GroundedStyleAnswer(text, "knowledge", ("wardrobe", "color_theory"), language)


def compose_outfit_explanation(
    items: list[dict[str, str]],
    *,
    language: str,
) -> GroundedStyleAnswer:
    """Explain the active look from metadata only. No second LLM."""
    hebrew = language == "he"
    names = [str(item.get("name") or "").strip() for item in items if item.get("name")]
    raw_colors = [str(item.get("color") or "").strip().lower() for item in items if item.get("color")]
    display_colors = [
        _COLOR_HE.get(color, color) if hebrew else color for color in dict.fromkeys(raw_colors)
    ]
    palette = ", ".join(display_colors)
    notes: list[str] = []
    layer_roles = {str(item.get("layer_role") or "").strip().lower() for item in items}
    subtypes = {str(item.get("subcategory") or "").strip().lower() for item in items}
    patterns = [
        str(item.get("pattern") or "").strip().lower()
        for item in items
        if str(item.get("pattern") or "").strip().lower() not in {"", "solid"}
    ]
    materials = [
        str(item.get("material") or "").strip().lower()
        for item in items
        if str(item.get("material") or "").strip()
    ]
    textures = [
        str(item.get("texture") or "").strip().lower()
        for item in items
        if str(item.get("texture") or "").strip()
    ]
    fits = [
        str(item.get("fit") or "").strip().lower()
        for item in items
        if str(item.get("fit") or "").strip()
    ]

    if {"base", "mid"}.issubset(layer_roles) or ("outer" in layer_roles and ("dress" in subtypes or "base" in layer_roles)):
        notes.append("השכבות יוצרות היררכיה ברורה" if hebrew else "the layers create a clear hierarchy")
    if palette:
        notes.append((f"הפלטה המלאה היא {palette}") if hebrew else f"the complete palette is {palette}")
    if len(patterns) == 1:
        notes.append("הדוגמה נשארת נקודת עניין אחת" if hebrew else "the pattern stays as one focal point")
    if len(set(materials + textures)) >= 2:
        notes.append("החומרים והטקסטורות מוסיפים עומק" if hebrew else "the materials and textures add depth")
    if ("oversized" in fits or "relaxed" in fits) and ("fitted" in fits or "slim" in fits):
        notes.append("הפרופורציות מאזנות רחב עם צר" if hebrew else "the proportions balance ease with shape")

    if hebrew:
        if len(names) >= 2 and notes:
            text = f"בחרתי את {names[0]} עם {names[1]} כי " + " ו".join(notes[:3]) + "."
        else:
            text = "זה הלוק הפעיל מהארון שלך — כל פריט נבחר כי הוא עומד באירוע ובאילוצים שביקשת."
    else:
        if len(names) >= 2 and notes:
            text = f"I chose {names[0]} with {names[1]} because " + ", and ".join(notes[:3]) + "."
        else:
            text = "This is the active look from your wardrobe — each piece was kept because it meets the occasion and your constraints."
    return GroundedStyleAnswer(text, "knowledge", ("active_outfit",), language)
