"""Color normalization and harmony classification utilities."""

from __future__ import annotations

import re

NEUTRAL_COLORS: frozenset[str] = frozenset(
    {
        "black",
        "white",
        "ivory",
        "cream",
        "grey",
        "gray",
        "beige",
        "camel",
        "brown",
        "navy",
        "taupe",
        "charcoal",
        "khaki",
        "ecru",
        "sand",
        "stone",
    }
)

WARM_COLORS: frozenset[str] = frozenset(
    {
        "red",
        "orange",
        "yellow",
        "mustard",
        "brown",
        "coral",
        "rust",
        "terracotta",
        "burgundy",
        "maroon",
        "gold",
        "copper",
        "peach",
        "apricot",
    }
)

COOL_COLORS: frozenset[str] = frozenset(
    {
        "blue",
        "light blue",
        "turquoise",
        "teal",
        "purple",
        "green",
        "olive",
        "mint",
        "lavender",
        "lilac",
        "powder pink",
        "blush",
        "emerald",
        "bottle green",
        "forest green",
        "midnight navy",
    }
)

HIGH_SATURATION_COLORS: frozenset[str] = frozenset(
    {
        "neon",
        "lime",
        "hot pink",
        "fuchsia",
        "electric blue",
        "royal blue",
        "cobalt",
        "orange",
        "turquoise",
        "magenta",
        "red",
        "pink",
        "yellow",
        "purple",
        "emerald",
    }
)

COLORFUL_GARMENT_COLORS: frozenset[str] = frozenset(
    {
        "red",
        "fuchsia",
        "pink",
        "hot pink",
        "orange",
        "yellow",
        "emerald",
        "cobalt",
        "purple",
        "magenta",
        "turquoise",
        "lime",
        "coral",
        "burgundy",
    }
)

PASTEL_COLORS: frozenset[str] = frozenset(
    {
        "powder pink",
        "blush",
        "soft pink",
        "lavender",
        "lilac",
        "light blue",
        "mint",
        "peach",
        "cream",
        "ivory",
    }
)

COMPLEMENTARY_PAIRS: tuple[tuple[str, str], ...] = (
    ("blue", "orange"),
    ("navy", "mustard"),
    ("red", "green"),
    ("yellow", "purple"),
    ("pink", "olive"),
    ("turquoise", "coral"),
    ("cobalt", "camel"),
    ("burgundy", "forest green"),
)

ANALOGOUS_GROUPS: tuple[frozenset[str], ...] = (
    frozenset({"blue", "light blue", "turquoise", "navy"}),
    frozenset({"mustard", "orange", "brown", "rust", "terracotta"}),
    frozenset({"pink", "purple", "burgundy", "lilac", "lavender"}),
    frozenset({"ivory", "beige", "camel", "brown", "taupe"}),
    frozenset({"light grey", "grey", "charcoal", "black"}),
)

MONOCHROMATIC_GROUPS: tuple[frozenset[str], ...] = (
    frozenset({"ivory", "beige", "camel", "brown", "taupe"}),
    frozenset({"light grey", "grey", "charcoal", "black"}),
    frozenset({"navy", "blue", "light blue"}),
    frozenset({"blush", "powder pink", "soft pink", "antique rose"}),
)

RELIABLE_PAIRINGS: frozenset[frozenset[str]] = frozenset(
    frozenset(pair)
    for pair in (
        ("white", "camel"),
        ("white", "black"),
        ("black", "beige"),
        ("black", "powder pink"),
        ("grey", "white"),
        ("navy", "white"),
        ("navy", "camel"),
        ("olive", "ivory"),
        ("burgundy", "black"),
        ("brown", "ivory"),
        ("brown", "light blue"),
        ("powder pink", "grey"),
        ("olive", "white"),
        ("mustard", "navy"),
        ("black", "red"),
        ("taupe", "white"),
        ("grey", "burgundy"),
        ("blue", "brown"),
        ("black", "bottle green"),
    )
)

_COLOR_ALIASES: dict[str, str] = {
    "gray": "grey",
    "off white": "ivory",
    "off-white": "ivory",
    "ecru": "ivory",
    "tan": "beige",
    "sand": "beige",
    "stone": "taupe",
    "midnight": "midnight navy",
    "midnight blue": "midnight navy",
    "dark navy": "navy",
    "denim blue": "blue",
    "denim": "blue",
    "forest": "forest green",
    "bottle": "bottle green",
    "powder": "powder pink",
    "soft pink": "blush",
    "antique rose": "blush",
    "emerald green": "emerald",
}


def normalize_color(value: str | None) -> str | None:
    """Normalize a free-text color label to a canonical token."""
    if value is None:
        return None
    cleaned = re.sub(r"\s+", " ", value.strip().lower())
    if not cleaned:
        return None
    if cleaned in _COLOR_ALIASES:
        return _COLOR_ALIASES[cleaned]
    for alias, canonical in _COLOR_ALIASES.items():
        if alias in cleaned:
            return canonical
    return cleaned


def normalize_colors(values: list[str | None]) -> list[str]:
    """Return deduplicated normalized colors preserving order."""
    seen: set[str] = set()
    normalized: list[str] = []
    for value in values:
        color = normalize_color(value)
        if color is None or color in seen:
            continue
        seen.add(color)
        normalized.append(color)
    return normalized


def is_neutral(color: str) -> bool:
    return color in NEUTRAL_COLORS


def is_warm(color: str) -> bool:
    return color in WARM_COLORS


def is_cool(color: str) -> bool:
    return color in COOL_COLORS


def is_high_saturation(color: str) -> bool:
    lowered = color.lower()
    if lowered in HIGH_SATURATION_COLORS:
        return True
    return any(token in lowered for token in HIGH_SATURATION_COLORS)


def is_colorful_garment(color: str | None) -> bool:
    """Return True when a garment color contributes to colorful outfit scoring."""
    normalized = normalize_color(color)
    if normalized is None:
        return False
    if normalized in COLORFUL_GARMENT_COLORS:
        return True
    return any(token in normalized for token in COLORFUL_GARMENT_COLORS)


def is_pastel(color: str) -> bool:
    return color in PASTEL_COLORS


def color_family(color: str) -> str:
    """Classify a color into a broad family for dominance counting."""
    if is_neutral(color):
        return "neutral"
    if is_warm(color):
        return "warm"
    if is_cool(color):
        return "cool"
    if is_high_saturation(color):
        return "vivid"
    if is_pastel(color):
        return "pastel"
    return "other"


def dominant_color_families(colors: list[str]) -> list[str]:
    """Return distinct non-neutral colors treated as dominant families."""
    families: list[str] = []
    seen: set[str] = set()
    for color in colors:
        if is_neutral(color):
            continue
        if color in seen:
            continue
        seen.add(color)
        families.append(color)
    return families


REQUESTED_COLOR_FAMILIES: dict[str, frozenset[str]] = {
    "red": frozenset({"red", "burgundy", "maroon", "crimson", "wine", "ruby", "coral"}),
    "blue": frozenset({"blue", "navy", "cobalt", "light blue", "turquoise", "teal", "denim"}),
    "green": frozenset({"green", "olive", "emerald", "forest green", "bottle green", "mint"}),
    "pink": frozenset({"pink", "blush", "powder pink", "soft pink", "hot pink", "fuchsia", "magenta"}),
    "purple": frozenset({"purple", "lavender", "lilac", "plum"}),
    "orange": frozenset({"orange", "coral", "rust", "terracotta", "peach", "apricot"}),
    "yellow": frozenset({"yellow", "mustard", "gold"}),
    "brown": frozenset({"brown", "camel", "tan", "beige", "taupe", "chocolate"}),
    "grey": frozenset({"grey", "gray", "charcoal", "silver"}),
    "gray": frozenset({"grey", "gray", "charcoal", "silver"}),
    "black": frozenset({"black", "charcoal"}),
    "white": frozenset({"white", "ivory", "cream", "ecru"}),
    "navy": frozenset({"navy", "midnight navy", "blue"}),
    "beige": frozenset({"beige", "camel", "tan", "taupe", "sand", "stone"}),
    "burgundy": frozenset({"burgundy", "maroon", "wine", "red"}),
    "maroon": frozenset({"maroon", "burgundy", "wine", "red"}),
}


def expand_requested_color(requested: str) -> frozenset[str]:
    """Return acceptable wardrobe color tokens for an explicit user request."""
    normalized = normalize_color(requested) or requested.strip().lower()
    if not normalized:
        return frozenset()
    family = REQUESTED_COLOR_FAMILIES.get(normalized)
    if family is not None:
        return family
    return frozenset({normalized})


def collect_garment_colors(*values: str | None) -> set[str]:
    """Normalize garment color labels from metadata and wardrobe fields."""
    return set(normalize_colors(list(values)))


def garment_matches_requested_color(
    *,
    garment_colors: set[str],
    requested_color: str,
) -> bool:
    """Return True when a garment satisfies an explicit requested color."""
    if not garment_colors:
        return False
    acceptable = expand_requested_color(requested_color)
    return any(color in acceptable for color in garment_colors)


def outfit_matches_requested_colors(
    garment_color_groups: list[set[str]],
    requested_colors: tuple[str, ...],
) -> bool:
    """Return True when at least one garment honors an explicit color request."""
    if not requested_colors:
        return True
    flattened = set().union(*garment_color_groups) if garment_color_groups else set()
    if not flattened:
        return False
    return any(
        garment_matches_requested_color(garment_colors=flattened, requested_color=requested)
        for requested in requested_colors
    )


def pairs_match(set_a: frozenset[str], color_a: str, color_b: str) -> bool:
    return color_a in set_a and color_b in set_a
