"""Strict caption grounding against locked outfit items."""

from __future__ import annotations

import re
from dataclasses import dataclass

_GARMENT_TYPE_KEYWORDS: frozenset[str] = frozenset(
    {
        "dress",
        "gown",
        "sneaker",
        "trainer",
        "boot",
        "bootie",
        "jean",
        "denim",
        "jacket",
        "blazer",
        "coat",
        "cardigan",
        "hoodie",
        "sweater",
        "jumper",
        "skirt",
        "trouser",
        "pant",
        "chino",
        "short",
        "legging",
        "shirt",
        "blouse",
        "top",
        "tee",
        "t-shirt",
        "tshirt",
        "tank",
        "camisole",
        "heel",
        "pump",
        "flat",
        "loafer",
        "oxford",
        "sandal",
        "espadrille",
        "mule",
        "suit",
        "jumpsuit",
        "romper",
        "overalls",
        "vest",
        "waistcoat",
        "scarf",
        "belt",
        "bag",
        "purse",
        "handbag",
        "clutch",
        "hat",
        "cap",
        "beanie",
        "jewelry",
        "necklace",
        "earring",
        "bracelet",
        "watch",
        "brooch",
        "tie",
        "bow",
        "accessory",
        "accessories",
    }
)

_FABRIC_KEYWORDS: frozenset[str] = frozenset(
    {
        "cotton",
        "linen",
        "silk",
        "cashmere",
        "wool",
        "denim",
        "leather",
        "suede",
        "satin",
        "velvet",
        "chiffon",
        "knit",
        "jersey",
        "tweed",
        "corduroy",
        "lace",
        "mesh",
        "nylon",
        "polyester",
        "viscose",
    }
)

_COLOR_KEYWORDS: frozenset[str] = frozenset(
    {
        "white",
        "black",
        "cream",
        "ivory",
        "beige",
        "navy",
        "blue",
        "red",
        "green",
        "pink",
        "blush",
        "grey",
        "gray",
        "brown",
        "tan",
        "camel",
        "burgundy",
        "maroon",
        "olive",
        "yellow",
        "gold",
        "silver",
        "orange",
        "purple",
        "lavender",
        "nude",
        "charcoal",
        "khaki",
        "rust",
        "teal",
        "coral",
        "metallic",
        "bronze",
        "copper",
    }
)

_WORD_PATTERN = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


@dataclass(frozen=True)
class CaptionGroundingResult:
    """Outcome of checking a caption against a locked outfit."""

    is_grounded: bool
    violations: tuple[str, ...] = ()


@dataclass(frozen=True)
class LockedOutfitLexicon:
    """Allowed vocabulary derived from locked outfit items."""

    allowed_garment_types: frozenset[str]
    allowed_colors: frozenset[str]
    allowed_fabrics: frozenset[str]
    allowed_tokens: frozenset[str]
    item_names: tuple[str, ...]


def build_locked_outfit_lexicon(items: tuple[dict[str, str], ...]) -> LockedOutfitLexicon:
    """Build the allowed vocabulary from locked outfit item metadata."""
    garment_types: set[str] = set()
    colors: set[str] = set()
    fabrics: set[str] = set()
    tokens: set[str] = set()
    names: list[str] = []

    for item in items:
        name = (item.get("name") or "").strip()
        if name:
            names.append(name)
            tokens.update(_tokenize(name))

        category = (item.get("category") or "").strip()
        if category:
            tokens.update(_tokenize(category))
            garment_types.update(_extract_garment_types(category))

        color = (item.get("color") or "").strip()
        if color:
            colors.update(_tokenize(color))
            tokens.update(_tokenize(color))

        material = (item.get("material") or "").strip()
        if material:
            fabrics.update(_tokenize(material))
            tokens.update(_tokenize(material))

        for word in _tokenize(name):
            if word in _GARMENT_TYPE_KEYWORDS:
                garment_types.add(_singularize(word))
            if word in _FABRIC_KEYWORDS:
                fabrics.add(word)
            if word in _COLOR_KEYWORDS:
                colors.add(word)

    for item in items:
        for field in ("name", "category"):
            value = (item.get(field) or "").strip().lower()
            for keyword in _GARMENT_TYPE_KEYWORDS:
                if keyword in value.replace("-", " "):
                    garment_types.add(_singularize(keyword))

    return LockedOutfitLexicon(
        allowed_garment_types=frozenset(garment_types),
        allowed_colors=frozenset(colors),
        allowed_fabrics=frozenset(fabrics),
        allowed_tokens=frozenset(tokens),
        item_names=tuple(names),
    )


def check_caption_grounding(
    caption: str,
    locked_outfit_items: tuple[dict[str, str], ...],
) -> CaptionGroundingResult:
    """Return whether a caption only references garments present in the locked outfit."""
    if not caption.strip() or not locked_outfit_items:
        return CaptionGroundingResult(is_grounded=True)

    lexicon = build_locked_outfit_lexicon(locked_outfit_items)
    caption_words = _tokenize(caption)
    violations: list[str] = []

    for word in caption_words:
        singular = _singularize(word)
        if singular in _GARMENT_TYPE_KEYWORDS and not _garment_type_allowed(singular, lexicon):
            violations.append(singular)
            continue
        if word in _FABRIC_KEYWORDS and word not in lexicon.allowed_fabrics:
            violations.append(word)
            continue
        if word in _COLOR_KEYWORDS and word not in lexicon.allowed_colors:
            violations.append(word)

    deduped = tuple(dict.fromkeys(violations))
    return CaptionGroundingResult(is_grounded=not deduped, violations=deduped)


def build_grounded_fallback_caption(
    locked_outfit_items: tuple[dict[str, str], ...],
    *,
    occasion: str | None = None,
    seed: str = "fallback",
) -> str:
    """Build an elegant fallback caption using only locked outfit item names."""
    from app.ai.persona.expressions import (
        OUTFIT_CLOSING_EXPRESSIONS,
        OUTFIT_OPENING_EXPRESSIONS,
        pick_phrase,
    )

    names = [item.get("name", "").strip() for item in locked_outfit_items if item.get("name")]
    colors = [item.get("color", "").strip() for item in locked_outfit_items if item.get("color")]
    if not names:
        return pick_phrase(OUTFIT_CLOSING_EXPRESSIONS, seed=f"closing:{seed}")

    opening = pick_phrase(OUTFIT_OPENING_EXPRESSIONS, seed=f"opening:{seed}")
    if len(names) == 1:
        core = f"{opening} built around the {names[0]}"
    elif len(names) == 2:
        core = f"{opening} the {names[0]} with the {names[1]}"
    else:
        joined = ", ".join(names[:-1])
        core = f"{opening} the {joined}, and the {names[-1]}"

    color_note = ""
    if colors:
        palette = ", ".join(dict.fromkeys(colors[:3]))
        color_note = f" The {palette} palette carries the look."

    if occasion:
        body = f"{core}{color_note} It works beautifully for {occasion.replace('_', ' ')}."
    else:
        body = f"{core}{color_note}"

    digest_seed = f"closing:{seed}:{len(names)}"
    if int(pick_phrase(("0", "1", "2"), seed=digest_seed)) == "0":
        closing = pick_phrase(OUTFIT_CLOSING_EXPRESSIONS, seed=digest_seed)
        return f"{body} {closing}"
    return body


def build_grounding_retry_instruction(
    locked_outfit_items: tuple[dict[str, str], ...],
    violations: tuple[str, ...],
) -> str:
    """Build a correction instruction for caption regeneration."""
    item_lines = []
    for item in locked_outfit_items:
        name = item.get("name", "").strip()
        category = item.get("category", "").strip()
        if not name:
            continue
        suffix = f" ({category})" if category else ""
        item_lines.append(f"- {name}{suffix}")

    violation_text = ", ".join(violations) if violations else "unspecified garments"
    items_block = "\n".join(item_lines) if item_lines else "- Use only the locked outfit items."
    return (
        "## Caption Correction Required\n"
        "The outfit has already been selected and cannot be modified.\n"
        f"Your previous caption mentioned items that are NOT in the locked outfit: {violation_text}.\n"
        "Write one short first-person caption describing ONLY these exact items:\n"
        f"{items_block}\n"
        "Never mention dresses, sneakers, boots, jeans, jackets, accessories, colors, or fabrics "
        "unless they appear in the list above."
    )


def _garment_type_allowed(garment_type: str, lexicon: LockedOutfitLexicon) -> bool:
    if garment_type in lexicon.allowed_garment_types:
        return True
    if garment_type in lexicon.allowed_tokens:
        return True
    for token in lexicon.allowed_tokens:
        if garment_type in token or token in garment_type:
            return True
    for name in lexicon.item_names:
        normalized_name = name.lower()
        if garment_type in normalized_name:
            return True
    return False


def _extract_garment_types(text: str) -> set[str]:
    types: set[str] = set()
    for word in _tokenize(text):
        singular = _singularize(word)
        if singular in _GARMENT_TYPE_KEYWORDS:
            types.add(singular)
    return types


def _tokenize(text: str) -> set[str]:
    return {match.group(0) for match in _WORD_PATTERN.finditer(text.lower())}


def _singularize(word: str) -> str:
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        return word[:-1]
    return word
