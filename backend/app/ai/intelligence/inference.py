"""Category and tag inference for texture and silhouette signals."""

from __future__ import annotations

import re

TEXTURE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "leather": ("leather", "suede", "patent"),
    "cashmere": ("cashmere", "wool knit", "merino"),
    "silk": ("silk", "satin", "chiffon", "crepe"),
    "denim": ("denim", "jean", "jeans"),
    "linen": ("linen",),
    "lace": ("lace", "crochet"),
    "knit": ("knit", "knitwear", "sweater", "cardigan"),
    "wool": ("wool", "tweed", "flannel"),
    "cotton": ("cotton", "poplin", "jersey", "tee", "t-shirt"),
}

SILHOUETTE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "oversized": ("oversized", "boxy", "relaxed fit"),
    "tailored": ("blazer", "trouser", "pencil", "structured", "tailored"),
    "slim": ("slim", "fitted", "skinny", "straight leg"),
    "flowing": ("maxi", "flowy", "draped", "a-line", "wrap"),
    "sporty": ("hoodie", "track", "legging", "sneaker", "athletic"),
}

STATEMENT_KEYWORDS: tuple[str, ...] = (
    "statement",
    "bold",
    "printed",
    "print",
    "patterned",
    "metallic",
    "neon",
    "oversized",
    "dramatic",
    "embellished",
)

CATEGORY_TEXTURE_DEFAULTS: dict[str, str] = {
    "jeans": "denim",
    "denim": "denim",
    "blazer": "wool",
    "coat": "wool",
    "knit": "knit",
    "sweater": "knit",
    "cardigan": "knit",
    "blouse": "silk",
    "dress": "silk",
    "skirt": "silk",
    "loafers": "leather",
    "boots": "leather",
    "bag": "leather",
    "handbag": "leather",
}


def _search_blob(*parts: str | None) -> str:
    return " ".join(part.lower() for part in parts if part).strip()


def infer_textures(*, name: str, category: str, tags: list[str] | None = None) -> list[str]:
    """Infer likely textures from available metadata."""
    blob = _search_blob(name, category, " ".join(tags or []))
    textures: list[str] = []
    for texture, keywords in TEXTURE_KEYWORDS.items():
        if any(keyword in blob for keyword in keywords):
            textures.append(texture)
    if not textures:
        for token, texture in CATEGORY_TEXTURE_DEFAULTS.items():
            if token in blob:
                textures.append(texture)
                break
    return textures


def infer_silhouette(*, name: str, category: str, tags: list[str] | None = None) -> str | None:
    """Infer a silhouette signal from available metadata."""
    blob = _search_blob(name, category, " ".join(tags or []))
    for silhouette, keywords in SILHOUETTE_KEYWORDS.items():
        if any(keyword in blob for keyword in keywords):
            return silhouette
    if "dress" in blob or "skirt" in blob:
        return "flowing"
    if "blazer" in blob or "trouser" in blob or "pant" in blob:
        return "tailored"
    return None


def is_statement_candidate(
    *,
    name: str,
    category: str,
    color: str | None,
    tags: list[str] | None = None,
) -> bool:
    """Heuristically detect whether an item may act as a statement piece."""
    blob = _search_blob(name, category, color, " ".join(tags or []))
    if any(keyword in blob for keyword in STATEMENT_KEYWORDS):
        return True
    from app.ai.intelligence.color_utils import is_colorful_garment, is_high_saturation, normalize_color

    normalized = normalize_color(color)
    if normalized is not None and (is_colorful_garment(normalized) or is_high_saturation(normalized)):
        return True
    return False


def normalize_tag_list(tags: list[str] | None) -> list[str]:
    if not tags:
        return []
    return [re.sub(r"\s+", " ", tag.strip().lower()) for tag in tags if tag.strip()]
