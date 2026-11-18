"""Localized display names for wardrobe garments."""

from __future__ import annotations

import re
from typing import Any

from app.ai.schemas.garment_metadata import GarmentFashionMetadata

_HEBREW = re.compile(r"[\u0590-\u05ff]")
_TYPE_HE: dict[str, str] = {
    "slip_dress": "שמלת סליפ",
    "mini_dress": "שמלה מיני",
    "midi_dress": "שמלה מידי",
    "maxi_dress": "שמלה מקסי",
    "dress": "שמלה",
    "t_shirt": "טי שרט",
    "shirt": "חולצה",
    "blouse": "חולצה",
    "sweater": "סוודר",
    "cardigan": "קרדיגן",
    "jeans": "ג'ינס",
    "trousers": "מכנסיים",
    "pants": "מכנסיים",
    "skirt": "חצאית",
    "blazer": "בלייזר",
    "jacket": "ז'קט",
    "coat": "מעיל",
    "sneaker": "סניקרס",
    "sneakers": "סניקרס",
    "loafer": "לופרים",
    "heel": "עקבים",
    "heels": "עקבים",
    "boot": "מגפיים",
    "sandal": "סנדלים",
    "flat": "נעליים שטוחות",
    "mule": "מיול",
    "slingback": "סלינגבק",
    "tote": "תיק טוט",
    "bag": "תיק",
    "top": "חולצה",
    "bottom": "חלק תחתון",
    "shoe": "נעליים",
    "shoes": "נעליים",
    "outer": "עליונית",
}

_TYPE_EN: dict[str, str] = {
    "t_shirt": "T-shirt",
    "slip_dress": "slip dress",
    "mini_dress": "mini dress",
    "midi_dress": "midi dress",
    "maxi_dress": "maxi dress",
    "bottom": "bottom",
    "outer": "outer layer",
    "shoe": "shoes",
}

_COLOR_HE: dict[str, str] = {
    "black": "שחורה",
    "white": "לבנה",
    "ivory": "שנהב",
    "navy": "נייבי",
    "beige": "בז'",
    "blue": "כחולה",
    "red": "אדומה",
    "pink": "ורודה",
    "gray": "אפורה",
    "grey": "אפורה",
    "olive": "זית",
    "brown": "חומה",
    "cream": "קרם",
    "burgundy": "בורדו",
    "gold": "זהובה",
    "silver": "כסופה",
    "green": "ירוקה",
    "blush": "בלאש",
}

_MATERIAL_HE: dict[str, str] = {
    "knit": "סריג",
    "wool": "צמר",
    "cotton": "כותנה",
    "linen": "פשתן",
    "silk": "משי",
    "satin": "סאטן",
    "denim": "דנים",
    "leather": "עור",
    "suede": "זמש",
}

_KNOWN_BRANDS = {"nike", "zara", "adidas", "mango", "hm", "h&m", "uniqlo"}


def normalize_locale(value: str | None) -> str:
    token = (value or "").strip().lower().replace("_", "-")
    if token.startswith("he"):
        return "he"
    if token.startswith("en"):
        return "en"
    return "en"


def localize_garment_display_name(
    *,
    item: Any,
    metadata: GarmentFashionMetadata | None,
    locale: str | None,
) -> str:
    """Return a safe display name without changing canonical item data."""
    language = normalize_locale(locale)
    original_name = str(getattr(item, "name", "") or "").strip()
    metadata_name = (metadata.display_name if metadata else None) or ""
    explicit = metadata_name.strip()
    if language == "he":
        if explicit and _HEBREW.search(explicit):
            return explicit
        if original_name and _HEBREW.search(original_name):
            return original_name
        generated = _hebrew_name_from_metadata(item=item, metadata=metadata)
        return generated or "פריט לבוש"
    if explicit and not _HEBREW.search(explicit):
        return explicit
    return (original_name if original_name and not _HEBREW.search(original_name) else "") or _english_name_from_metadata(item=item, metadata=metadata) or "Wardrobe item"


def localize_garment_phrase(
    phrase: str,
    *,
    metadata: GarmentFashionMetadata | None,
    locale: str | None,
) -> str:
    """Safely replace a leaked canonical garment phrase when metadata supports it."""
    if normalize_locale(locale) != "he":
        return phrase
    display = _hebrew_name_from_metadata(item=None, metadata=metadata)
    return display or phrase


def replace_hebrew_taxonomy_leaks(
    text: str,
    *,
    items: list[Any] | tuple[Any, ...],
    locale: str | None,
) -> tuple[str, bool]:
    """Replace obvious English taxonomy leaks with localized item display names."""
    if normalize_locale(locale) != "he" or not text:
        return text, False
    repaired = text
    changed = False
    for item in items:
        metadata = getattr(item, "fashion_metadata", None)
        if isinstance(metadata, dict):
            metadata = GarmentFashionMetadata.model_validate(metadata)
        if not isinstance(metadata, GarmentFashionMetadata):
            metadata = None
        display = localize_garment_display_name(item=item, metadata=metadata, locale="he")
        candidates = _english_candidates(item=item, metadata=metadata)
        for candidate in sorted(candidates, key=len, reverse=True):
            pattern = re.compile(rf"(?<![A-Za-z]){re.escape(candidate)}(?![A-Za-z])", re.IGNORECASE)
            repaired, count = pattern.subn(display, repaired)
            changed = changed or count > 0
    return repaired, changed


def has_hebrew_taxonomy_leak(text: str) -> bool:
    lowered = f" {text.lower()} "
    types = "|".join(re.escape(token) for token in _TYPE_HE)
    colors = "|".join(re.escape(token) for token in _COLOR_HE)
    return bool(
        re.search(rf"\b({colors})\s+({types})\b", lowered)
        or re.search(rf"\b({types})\s+({colors})\b", lowered)
    )


def _hebrew_name_from_metadata(*, item: Any, metadata: GarmentFashionMetadata | None) -> str:
    type_key = _first_value(
        getattr(metadata, "subcategory", None),
        getattr(metadata, "shoe_type", None),
        getattr(metadata, "bag_type", None),
        getattr(metadata, "engine_bucket", None),
        getattr(metadata, "category", None),
        getattr(item, "category", None),
    )
    type_he = _TYPE_HE.get(type_key) or _TYPE_HE.get(type_key.replace(" ", "_"))
    material = _MATERIAL_HE.get(_normalize_token(getattr(metadata, "material", None)))
    color = _COLOR_HE.get(_normalize_token(getattr(metadata, "primary_color", None)))
    if not color:
        color = _COLOR_HE.get(_normalize_token(getattr(item, "color", None)))
    parts = [part for part in (type_he, material, color) if part]
    return " ".join(parts)


def _english_name_from_metadata(*, item: Any, metadata: GarmentFashionMetadata | None) -> str:
    type_key = _first_value(
        getattr(metadata, "subcategory", None),
        getattr(metadata, "shoe_type", None),
        getattr(metadata, "bag_type", None),
        getattr(metadata, "engine_bucket", None),
        getattr(metadata, "category", None),
        getattr(item, "category", None),
    )
    from app.ai.styling.garment_vocab import display_name_en
    return display_name_en(
        engine_bucket=getattr(metadata, "engine_bucket", None), subtype=type_key or None,
        color=getattr(metadata, "primary_color", None) or getattr(item, "color", None),
        material=getattr(metadata, "material", None), length=getattr(metadata, "length", None),
        color_detail=getattr(metadata, "color_detail", None), pattern=getattr(metadata, "pattern", None),
        pattern_detail=getattr(metadata, "pattern_detail", None),
    )


def _english_candidates(*, item: Any, metadata: GarmentFashionMetadata | None) -> set[str]:
    values = {
        str(getattr(item, "name", "") or "").strip(),
        _english_name_from_metadata(item=item, metadata=metadata),
    }
    color = _normalize_token(getattr(metadata, "primary_color", None)) or _normalize_token(
        getattr(item, "color", None)
    )
    type_values = [
        getattr(metadata, "subcategory", None),
        getattr(metadata, "shoe_type", None),
        getattr(metadata, "bag_type", None),
        getattr(metadata, "engine_bucket", None),
        getattr(metadata, "category", None),
        getattr(item, "category", None),
    ]
    for raw_type in type_values:
        garment_type = _normalize_token(raw_type)
        if garment_type:
            values.add(garment_type.replace("_", " "))
            if color:
                values.add(f"{color.replace('_', ' ')} {garment_type.replace('_', ' ')}")
                values.add(f"{garment_type.replace('_', ' ')} {color.replace('_', ' ')}")
    return {
        value
        for value in values
        if value and not _HEBREW.search(value) and value.lower() not in _KNOWN_BRANDS
    }


def _first_value(*values: object) -> str:
    for value in values:
        token = _normalize_token(value)
        if token:
            return token
    return ""


def _normalize_token(value: object) -> str:
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
