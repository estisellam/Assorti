"""Controlled garment vocabulary. Internal ids stay English; UI translates."""

from __future__ import annotations

ENGINE_BUCKETS = frozenset(
    {
        "top",
        "bottom",
        "dress",
        "shoe",
        "outer",
        "bag",
        "belt",
        "scarf",
        "jewelry",
        "hat",
        "watch",
        "sunglasses",
        "other",
    }
)

SUBTYPES: dict[str, frozenset[str]] = {
    "top": frozenset({"t_shirt", "shirt", "blouse", "tank", "camisole", "crop_top", "polo", "sweater", "hoodie", "vest", "bodysuit", "tunic"}),
    "bottom": frozenset({"jeans", "trousers", "wide_leg_trousers", "leggings", "shorts", "mini_skirt", "midi_skirt", "maxi_skirt", "skirt"}),
    "dress": frozenset({"mini_dress", "midi_dress", "maxi_dress", "shirt_dress", "slip_dress"}),
    "shoe": frozenset({"sneaker", "loafer", "boot", "ankle_boot", "heel", "pump", "sandal", "flat", "mule", "slide", "slingback"}),
    "outer": frozenset({"blazer", "jacket", "denim_jacket", "leather_jacket", "coat", "trench", "overshirt", "cardigan"}),
    "bag": frozenset({"tote", "shoulder_bag", "crossbody", "clutch", "backpack", "bucket_bag", "shoulder", "crescent"}),
    "belt": frozenset({"waist_belt", "chain_belt"}),
    "scarf": frozenset({"scarf", "shawl", "stole"}),
    "jewelry": frozenset({"necklace", "earrings", "bracelet", "ring", "brooch"}),
    "hat": frozenset({"cap", "beanie", "beret", "sun_hat"}),
    "watch": frozenset({"watch"}),
    "sunglasses": frozenset({"sunglasses"}),
    # Preserve engine slots: hosiery is never a core bottom or a shoe.
    "other": frozenset({"socks", "ankle_socks", "crew_socks", "knee_high_socks", "tights", "pantyhose", "stockings", "hosiery", "gloves", "hair_clip", "headband"}),
}

COLORS = frozenset(
    {
        "black",
        "white",
        "ivory",
        "gray",
        "navy",
        "beige",
        "brown",
        "olive",
        "blush",
        "red",
        "pink",
        "blue",
        "green",
        "gold",
        "silver",
        "burgundy",
        "cream",
        "purple",
        "yellow",
        "orange",
        "teal",
    }
)

PATTERNS = frozenset({"solid", "stripe", "check", "print", "animal", "floral", "plaid", "polka_dot", "geometric", "abstract", "graphic", "text_logo", "color_block", "other"})
PATTERN_DETAILS = frozenset({"leopard", "zebra", "snake"})
COLOR_DETAIL_FAMILIES = {
    "mint": "green", "sage": "green", "forest_green": "green", "emerald": "green",
    "light_blue": "blue", "sky_blue": "blue", "powder_blue": "blue", "cobalt": "blue", "royal_blue": "blue",
    "charcoal": "gray", "light_gray": "gray", "dark_gray": "gray",
    "dusty_pink": "pink", "fuchsia": "pink", "lavender": "purple", "lilac": "purple", "mauve": "purple",
    "mustard": "yellow", "pale_yellow": "yellow", "rust": "orange", "terracotta": "orange",
    "taupe": "beige", "camel": "brown", "chocolate": "brown", "espresso": "brown", "turquoise": "teal",
}
COLOR_DETAILS = frozenset(COLOR_DETAIL_FAMILIES)
MATERIALS = frozenset({"cotton", "denim", "knit", "wool", "linen", "silk", "satin", "leather", "suede", "jersey", "synthetic", "mesh", "velvet", "chiffon", "crochet", "other"})
TEXTURES = frozenset({"smooth", "ribbed", "chunky_knit", "fine_knit", "fuzzy", "structured", "washed", "pleated", "quilted", "sheer", "lace", "crochet_open_knit", "other"})
LAYER_ROLES = frozenset({"base", "mid", "outer", "standalone"})
PATTERN_SCALES = frozenset({"subtle", "medium", "bold"})
FITS = frozenset({"slim", "regular", "relaxed", "oversized", "fitted"})
# Shape/cut, distinct from FITS (tightness). e.g. an A-line skirt is "regular" fit
# but "a_line" silhouette; the two are independent axes.
SILHOUETTES = frozenset(
    {"a_line", "pencil", "straight", "flared", "wrap", "pleated", "bodycon", "shift", "fit_and_flare", "regular"}
)
STYLES = frozenset(
    {"minimalist", "classic", "romantic", "edgy", "streetwear", "old_money", "bohemian", "sporty", "glam"}
)
SEASONS = frozenset({"summer", "winter", "spring", "fall", "all_season"})
OCCASIONS = frozenset({"casual", "work", "formal", "evening", "everyday", "travel"})
LENGTHS = frozenset({"mini", "midi", "maxi", "cropped", "ankle", "full", "crew", "knee_high", "thigh_high"})
SLEEVES = frozenset({"sleeveless", "short", "three_quarter", "long"})
NECKLINES = frozenset({"crew", "v_neck", "scoop", "turtleneck", "collar"})
HEEL_CATEGORIES = frozenset({"flat", "block", "stiletto", "kitten", "wedge"})
SCENE_TYPES = frozenset(
    {"single_garment", "product_screenshot", "worn_outfit", "multiple_garments", "uncertain"}
)

BUCKET_TO_CATEGORY_SLUG = {
    "top": "tops",
    "bottom": "bottoms",
    "dress": "dresses",
    "outer": "outerwear",
    "shoe": "shoes",
    "bag": "bags",
    "belt": "accessories",
    "scarf": "accessories",
    "jewelry": "accessories",
    "hat": "accessories",
    "watch": "accessories",
    "sunglasses": "accessories",
    "other": "accessories",
}

# Skirts share the "bottom" engine bucket with trousers/jeans/shorts (so the
# recommendation engine still treats them as interchangeable bottoms), but the
# wardrobe UI gives them their own system category, separate from "Bottoms".
SKIRT_SUBTYPES = frozenset({"mini_skirt", "midi_skirt", "maxi_skirt", "skirt"})
UNCLASSIFIED_SLUG = "unclassified"
PLACEHOLDER_ITEM_NAMES = frozenset({"new item", "פריט חדש", "item"})


def is_placeholder_item_name(name: str | None) -> bool:
    """True while a photo upload still has the temporary name, before classification."""
    return (name or "").strip().lower() in PLACEHOLDER_ITEM_NAMES


def category_slug_for(bucket: str | None, subtype: str | None = None) -> str | None:
    """Wardrobe category slug for a resolved engine bucket (+ optional subtype)."""
    normalized_bucket = normalize_engine_bucket(bucket)
    if normalized_bucket == "bottom" and _norm(subtype) in SKIRT_SUBTYPES:
        return "skirts"
    return BUCKET_TO_CATEGORY_SLUG.get(normalized_bucket or "")

_ALIASES = {
    "tee": "t_shirt",
    "3/4": "three_quarter",
    "three-quarter": "three_quarter",
    "t-shirt": "t_shirt",
    "tshirt": "t_shirt",
    "pants": "trousers",
    "sneaker": "sneaker",
    "sneakers": "sneaker",
    "pump": "heel",
    "pumps": "heel",
    "mule": "mule",
    "slingback": "slingback",
    "sling_back": "slingback",
    "crescent": "crescent",
    "collared": "collar",
    "mock_neck": "turtleneck",
    "mockneck": "turtleneck",
    "high_neck": "turtleneck",
    "highneck": "turtleneck",
    "stripes": "stripe",
    "checks": "check",
    "plaid": "plaid",
    "polka_dot": "polka_dot",
    "graphic": "graphic",
    "mint": "green",
    "crochet": "crochet",
    "grey": "gray",
    "nude": "beige",
    "off-white": "ivory",
    "off_white": "ivory",
    "navy_blue": "navy",
    "dark_blue": "navy",
    "charcoal": "gray",
    "charcoal_gray": "gray",
    "charcoal_grey": "gray",
    "cream": "cream",
    "beige": "beige",
    "light_blue": "blue",
    "light_wash_blue": "blue",
    "lightwash_blue": "blue",
    "leopard": "animal",
    "zebra": "animal",
    "snake": "animal",
    "snake_print": "animal",
    "polka_dots": "polka_dot",
    "knitwear": "knit",
    "denim_jean": "jeans",
    "jean": "jeans",
}


def _norm(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip().lower().replace(" ", "_").replace("-", "_")
    return _ALIASES.get(text, text) or None


def normalize_token(value: str | None, allowed: frozenset[str]) -> str | None:
    if value and allowed == COLORS:
        shade = value.strip().lower().replace(" ", "_").replace("-", "_")
        if shade in COLOR_DETAIL_FAMILIES:
            return COLOR_DETAIL_FAMILIES[shade]
    token = _norm(value)
    if token in allowed:
        return token
    return None


def normalize_engine_bucket(value: str | None) -> str | None:
    return normalize_token(value, ENGINE_BUCKETS)


def subtype_bucket(subtype: str | None) -> str | None:
    """Map a unique Assorti subtype to its engine bucket. cardigan -> outer."""
    token = _norm(subtype)
    if not token:
        return None
    if token == "cardigan":
        return "outer"
    matches = [bucket for bucket, types in SUBTYPES.items() if token in types]
    if len(matches) == 1:
        return matches[0]
    return None


def default_layer_role(*, bucket: str | None, subtype: str | None) -> str | None:
    """Return a conservative semantic layer role from canonical taxonomy only."""
    token = _norm(subtype)
    if token in {"t_shirt", "tank", "camisole", "crop_top", "bodysuit"}:
        return "base"
    if token in {"sweater", "cardigan", "hoodie", "vest", "overshirt"}:
        return "mid"
    if token in {"blazer", "jacket", "denim_jacket", "leather_jacket", "coat", "trench"}:
        return "outer"
    if bucket == "outer":
        return "outer"
    if bucket == "dress":
        return "standalone"
    if bucket == "top" and token in {"shirt", "blouse", "polo", "tunic"}:
        return "standalone"
    return None


def keyword_bucket_override(*texts: str | None) -> str | None:
    """Hard safety net: a skirt is a bottom, never a dress, regardless of how the
    model phrased its bucket/subtype guess (e.g. "skirt", "a_line_skirt", a
    mis-tokenized compound that misses exact SUBTYPES matching). Takes priority
    over the model's own bucket guess."""
    for text in texts:
        if text and "skirt" in text.strip().lower():
            return "bottom"
    return None


def infer_engine_bucket(
    *,
    explicit: str | None = None,
    subtype: str | None = None,
    shoe_type: str | None = None,
    bag_type: str | None = None,
    raw_text_hints: tuple[str | None, ...] = (),
) -> str | None:
    """Prefer an explicit valid bucket unless a unique subtype contradicts it.

    `raw_text_hints` carries the model's *un-normalized* bucket/subtype strings
    so `keyword_bucket_override` still catches a skirt mentioned in a token
    that doesn't exactly match the controlled SUBTYPES vocabulary.
    """
    override = keyword_bucket_override(explicit, subtype, *raw_text_hints)
    if override:
        return override
    hinted = (
        subtype_bucket(subtype)
        or subtype_bucket(shoe_type)
        or subtype_bucket(bag_type)
    )
    named = normalize_engine_bucket(explicit)
    if hinted and named and hinted != named:
        return hinted
    return named or hinted


PLACEHOLDER_TOKENS = frozenset(
    {
        "specific_garment_type",
        "specific",
        "garment_type",
        "main_color",
        "primary_color",
        "if_applicable",
        "unknown",
        "unknown_value",
        "n_a",
        "na",
        "none",
    }
)


def reject_placeholder(value: str | None) -> str | None:
    token = _norm(value)
    if not token or token in PLACEHOLDER_TOKENS:
        return None
    return value


def extract_detail(value: str | None, allowed: frozenset[str]) -> str | None:
    """Keep a specific detail token without applying collapse aliases."""
    if not value:
        return None
    text = value.strip().lower().replace(" ", "_").replace("-", "_")
    return text if text in allowed else None


def confidence_band(confidence: float | None) -> str:
    if confidence is None:
        return "unknown"
    if confidence >= 0.8:
        return "high"
    if confidence >= 0.5:
        return "medium"
    if confidence > 0:
        return "low"
    return "unknown"


def display_name_he(
    *,
    engine_bucket: str | None,
    subtype: str | None,
    color: str | None,
    material: str | None,
    length: str | None,
) -> str:
    """Deterministic Hebrew display name from normalized fields."""
    color_he = {
        "black": "שחורה",
        "white": "לבנה",
        "ivory": "שנהב",
        "navy": "נייבי",
        "beige": "בז'",
        "blue": "כחולה",
        "red": "אדומה",
        "pink": "ורודה",
        "gray": "אפורה",
        "olive": "זית",
        "brown": "חומה",
        "cream": "קרם",
        "burgundy": "בורדו",
        "gold": "זהובה",
        "silver": "כסופה",
        "green": "ירוקה",
        "blush": "בלאש",
    }.get(color or "", "")
    material_he = {
        "satin": "סאטן",
        "silk": "משי",
        "denim": "דנים",
        "leather": "עור",
        "wool": "צמר",
        "cotton": "כותנה",
        "linen": "פשתן",
        "knit": "סריג",
        "crochet": "קרושה",
        "chiffon": "שיפון",
    }.get(material or "", "")
    type_he = {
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
        "mule": "מיול",
        "slingback": "סלינגבק",
        "crescent": "תיק חצי סהר",
        "jeans": "ג'ינס",
        "trousers": "מכנסיים",
        "skirt": "חצאית",
        "blazer": "בלייזר",
        "jacket": "ז'קט",
        "coat": "מעיל",
        "sneaker": "סניקרס",
        "loafer": "לופרים",
        "heel": "עקבים",
        "boot": "מגפיים",
        "sandal": "סנדלים",
        "flat": "נעליים שטוחות",
        "tote": "תיק טוט",
        "top": "חולצה",
        "bottom": "חלק תחתון",
        "shoe": "נעליים",
        "outer": "עליונית",
        "bag": "תיק",
    }.get(subtype or engine_bucket or "", "פריט")
    parts = [p for p in (type_he, material_he, color_he) if p]
    if length == "midi" and "מידי" not in type_he:
        parts.insert(1, "מידי")
    return " ".join(parts) if parts else "פריט חדש"


def display_name_en(*, engine_bucket: str | None, subtype: str | None,
                    color: str | None, material: str | None, length: str | None,
                    color_detail: str | None = None, pattern: str | None = None,
                    pattern_detail: str | None = None) -> str:
    """Name only normalized visible attributes; never invent missing details."""
    types = {"t_shirt": "T-shirt", "shoe": "shoes", "top": "top", "bottom": "bottoms",
             "outer": "outerwear", "other": "garment", "sneaker": "sneakers", "loafer": "loafers",
             "boot": "boots", "ankle_boot": "ankle boots", "heel": "heels", "pump": "pumps",
             "flat": "flats", "sandal": "sandals", "mule": "mules", "slide": "slides", "slingback": "slingbacks"}
    token = subtype or engine_bucket or "other"
    item_type = types.get(token, token.replace("_", " "))
    shade = color_detail if COLOR_DETAIL_FAMILIES.get(color_detail or "") == color else None
    color_name = (shade or color or "").replace("_", " ")
    if shade in {"mint", "sage", "emerald", "cobalt", "charcoal"}:
        color_name += " " + str(color)
    pattern_name = {"stripe": "striped", "check": "checked", "polka_dot": "polka-dot", "animal": "animal-print",
                    "graphic": "graphic-print", "text_logo": "logo-print", "color_block": "color-block"}.get(pattern, pattern or "")
    if pattern in {None, "solid", "other"}:
        pattern_name = ""
    elif pattern == "animal" and pattern_detail in PATTERN_DETAILS:
        pattern_name = pattern_detail + "-print"
    # Fiber composition is not established by appearance alone.
    surface = material if material in {"denim", "knit", "satin", "velvet", "crochet", "mesh", "suede"} else ""
    length_name = length.replace("_", " ") if length and length not in item_type.split() else ""
    name = " ".join(p for p in (color_name, pattern_name, surface, length_name, item_type) if p)
    return name[:1].upper() + name[1:]


BUCKET_LABEL_HE: dict[str, str] = {
    "top": "חולצות ועליוניות",
    "bottom": "מכנסיים וחצאיות",
    "dress": "שמלות",
    "outer": "מעילים ועליוניות",
    "shoe": "נעליים",
    "bag": "תיקים ואקססוריז",
    "belt": "חגורות",
    "scarf": "צעיפים",
    "jewelry": "תכשיטים",
    "hat": "כובעים",
    "watch": "שעונים",
    "sunglasses": "משקפי שמש",
    "other": "אחר",
}

LABEL_HE: dict[str, str] = {
    **BUCKET_LABEL_HE,
    "t_shirt": "טי שרט",
    "shirt": "חולצה",
    "blouse": "חולצה",
    "sweater": "סוודר",
    "cardigan": "קרדיגן",
    "tank": "גופייה",
    "jeans": "ג'ינס",
    "trousers": "מכנסיים",
    "skirt": "חצאית",
    "shorts": "שורט",
    "mini_dress": "שמלה מיני",
    "midi_dress": "שמלה מידי",
    "maxi_dress": "שמלה מקסי",
    "slip_dress": "שמלת סליפ",
    "blazer": "בלייזר",
    "jacket": "ז'קט",
    "coat": "מעיל",
    "trench": "טרנץ'",
    "sneaker": "סניקרס",
    "loafer": "לופרים",
    "boot": "מגפיים",
    "heel": "עקבים",
    "sandal": "סנדלים",
    "flat": "שטוח",
    "mule": "מיול",
    "slingback": "סלינגבק",
    "tote": "תיק טוט",
    "shoulder": "תיק כתף",
    "crossbody": "תיק קרוסבודי",
    "clutch": "קלאץ'",
    "backpack": "תיק גב",
    "crescent": "תיק חצי סהר",
    "black": "שחור",
    "white": "לבן",
    "ivory": "שנהב",
    "gray": "אפור",
    "navy": "נייבי",
    "beige": "בז'",
    "brown": "חום",
    "olive": "זית",
    "blush": "בלאש",
    "red": "אדום",
    "pink": "ורוד",
    "blue": "כחול",
    "green": "ירוק",
    "gold": "זהב",
    "silver": "כסף",
    "burgundy": "בורדו",
    "cream": "קרם",
    "mint": "מנטה",
    "solid": "חלק",
    "stripe": "פסים",
    "floral": "פרחוני",
    "check": "משבצות",
    "print": "הדפס",
    "animal": "הדפס חייתי",
    "leopard": "מנומר",
    "zebra": "זברה",
    "snake": "נחש",
    "cotton": "כותנה",
    "denim": "דנים",
    "silk": "משי",
    "satin": "סאטן",
    "wool": "צמר",
    "linen": "פשתן",
    "leather": "עור",
    "knit": "סריג",
    "chiffon": "שיפון",
    "crochet": "קרושה",
    "slim": "צמודה",
    "regular": "רגילה",
    "relaxed": "רפויה",
    "oversized": "אוברסייז",
    "fitted": "מותאמת",
    "mini": "מיני",
    "midi": "מידי",
    "maxi": "מקסי",
    "cropped": "קרופ",
    "ankle": "קרסול",
    "full": "מלא",
    "sleeveless": "ללא שרוול",
    "short": "שרוול קצר",
    "three_quarter": "שרוול שלושת רבעי",
    "long": "שרוול ארוך",
    "crew": "צווארון עגול",
    "v_neck": "צווארון וי",
    "scoop": "צווארון סקופ",
    "turtleneck": "גולף",
    "collar": "צווארון",
    "block": "בלוק",
    "stiletto": "סטיילטו",
    "kitten": "קיטן",
    "wedge": "וודג'",
    "single_garment": "פריט בודד",
    "product_screenshot": "תמונת מוצר",
    "worn_outfit": "לוק לבוש",
    "multiple_garments": "כמה פריטים",
    "uncertain": "לא ברור",
}

UNKNOWN_LABEL_HE = "לא זוהה"

LENGTH_BY_BUCKET: dict[str, frozenset[str]] = {
    "dress": frozenset({"mini", "midi", "maxi"}),
    "bottom": frozenset({"mini", "midi", "maxi", "cropped", "ankle", "full"}),
    "top": frozenset({"cropped"}),
    "outer": frozenset({"cropped"}),
    "other": frozenset({"ankle", "crew", "knee_high", "thigh_high", "full"}),
}
SLEEVE_BUCKETS = frozenset({"top", "outer", "dress"})
NECKLINE_BUCKETS = frozenset({"top", "outer", "dress"})
FIT_BUCKETS = frozenset({"top", "bottom", "dress", "outer"})
REVIEW_BUCKETS = ("top", "bottom", "dress", "outer", "shoe", "bag", "belt", "scarf", "jewelry", "hat", "watch", "sunglasses", "other")


def label_he(token: str | None) -> str:
    if not token:
        return UNKNOWN_LABEL_HE
    mapped = LABEL_HE.get(token)
    if mapped:
        return mapped
    return UNKNOWN_LABEL_HE


def subtype_allowed(bucket: str | None, subtype: str | None) -> bool:
    if not subtype:
        return True
    allowed = SUBTYPES.get(bucket or "")
    if allowed is None:
        return False
    return subtype in allowed


def visible_edit_fields(bucket: str | None) -> frozenset[str]:
    fields = {
        "engine_bucket",
        "subcategory",
        "primary_color",
        "secondary_colors",
        "pattern",
        "material",
        "color_detail",
        "pattern_detail",
    }
    if bucket in LENGTH_BY_BUCKET:
        fields.add("length")
    if bucket in SLEEVE_BUCKETS:
        fields.add("sleeve_length")
    if bucket in NECKLINE_BUCKETS:
        fields.add("neckline")
    if bucket in FIT_BUCKETS:
        fields.add("fit")
        fields.add("silhouette")
    if bucket == "shoe":
        fields.add("heel_category")
    return frozenset(fields)


def _normalize_color_distribution(
    *,
    primary: str | None,
    secondary: list[object],
    raw: dict[object, object],
) -> dict[str, int]:
    allowed = {token for token in [primary, *[s for s in secondary if isinstance(s, str)]] if token}
    parsed: dict[str, int] = {}
    for key, value in raw.items():
        color = normalize_token(str(key), COLORS)
        if not color or (allowed and color not in allowed):
            continue
        try:
            percent = int(value)
        except (TypeError, ValueError):
            continue
        if percent <= 0:
            continue
        parsed[color] = min(100, percent)
    if primary and primary not in parsed and parsed:
        remainder = max(0, 100 - sum(parsed.values()))
        parsed[primary] = remainder or 50
    total = sum(parsed.values())
    if total <= 0:
        return {}
    if total == 100:
        return parsed
    scaled = {color: max(1, round(share * 100 / total)) for color, share in parsed.items()}
    drift = sum(scaled.values()) - 100
    if drift and primary in scaled:
        scaled[primary] = max(1, scaled[primary] - drift)
    return scaled


def canonicalize_edit_tokens(values: dict[str, object]) -> dict[str, object]:
    """Keep only known English taxonomy tokens. Hebrew labels become None."""
    all_subtypes: set[str] = set()
    for group in SUBTYPES.values():
        all_subtypes.update(group)
    out = dict(values)
    bucket = out.get("engine_bucket")
    out["engine_bucket"] = normalize_engine_bucket(bucket if isinstance(bucket, str) else None)
    subtype = out.get("subcategory")
    out["subcategory"] = normalize_token(subtype if isinstance(subtype, str) else None, frozenset(all_subtypes))
    color = out.get("primary_color")
    out["primary_color"] = normalize_token(color if isinstance(color, str) else None, COLORS)
    secondary = out.get("secondary_colors")
    if isinstance(secondary, list):
        cleaned: list[str] = []
        for token in secondary:
            normalized = normalize_token(token if isinstance(token, str) else None, COLORS)
            if normalized and normalized != out.get("primary_color") and normalized not in cleaned:
                cleaned.append(normalized)
        out["secondary_colors"] = cleaned
    dist = out.get("color_distribution")
    if isinstance(dist, dict):
        out["color_distribution"] = _normalize_color_distribution(
            primary=out.get("primary_color") if isinstance(out.get("primary_color"), str) else None,
            secondary=list(out.get("secondary_colors") or []),
            raw=dist,
        )
    pattern = out.get("pattern")
    out["pattern"] = normalize_token(pattern if isinstance(pattern, str) else None, PATTERNS)
    material = out.get("material")
    out["material"] = normalize_token(material if isinstance(material, str) else None, MATERIALS)
    texture = out.get("texture")
    out["texture"] = normalize_token(texture if isinstance(texture, str) else None, TEXTURES)
    layer_role = out.get("layer_role")
    out["layer_role"] = normalize_token(layer_role if isinstance(layer_role, str) else None, LAYER_ROLES)
    pattern_scale = out.get("pattern_scale")
    out["pattern_scale"] = normalize_token(pattern_scale if isinstance(pattern_scale, str) else None, PATTERN_SCALES)
    fit = out.get("fit")
    out["fit"] = normalize_token(fit if isinstance(fit, str) else None, FITS)
    silhouette = out.get("silhouette")
    out["silhouette"] = normalize_token(silhouette if isinstance(silhouette, str) else None, SILHOUETTES)
    length = out.get("length")
    out["length"] = normalize_token(length if isinstance(length, str) else None, LENGTHS)
    sleeve = out.get("sleeve_length")
    out["sleeve_length"] = normalize_token(sleeve if isinstance(sleeve, str) else None, SLEEVES)
    neck = out.get("neckline")
    out["neckline"] = normalize_token(neck if isinstance(neck, str) else None, NECKLINES)
    heel = out.get("heel_category")
    out["heel_category"] = normalize_token(heel if isinstance(heel, str) else None, HEEL_CATEGORIES)
    detail = out.get("pattern_detail")
    out["pattern_detail"] = extract_detail(detail if isinstance(detail, str) else None, PATTERN_DETAILS)
    color_detail = out.get("color_detail")
    out["color_detail"] = extract_detail(color_detail if isinstance(color_detail, str) else None, COLOR_DETAILS)
    if not out["color_detail"]:
        out["color_detail"] = extract_detail(color if isinstance(color, str) else None, COLOR_DETAILS)
    if COLOR_DETAIL_FAMILIES.get(out["color_detail"]) != out.get("primary_color"):
        out["color_detail"] = None
    return apply_bucket_field_rules(out)


def apply_bucket_field_rules(values: dict[str, object]) -> dict[str, object]:
    """Drop attributes that cannot apply to the resolved engine bucket."""
    out = dict(values)
    bucket = out.get("engine_bucket") if isinstance(out.get("engine_bucket"), str) else None
    allowed_lengths = LENGTH_BY_BUCKET.get(bucket or "")
    if allowed_lengths is None or out.get("length") not in allowed_lengths:
        out["length"] = None
    if bucket not in SLEEVE_BUCKETS:
        out["sleeve_length"] = None
    if bucket not in NECKLINE_BUCKETS:
        out["neckline"] = None
    if bucket not in FIT_BUCKETS:
        out["fit"] = None
        out["silhouette"] = None
    subtype = out.get("subcategory") if isinstance(out.get("subcategory"), str) else None
    if not subtype_allowed(bucket, subtype):
        out["subcategory"] = None
        subtype = None
    if bucket != "shoe":
        out["shoe_type"] = None
        out["heel_category"] = None
        out["heel_height"] = None
        out["toe_shape"] = None
    elif subtype and subtype in SUBTYPES.get("shoe", frozenset()):
        out["shoe_type"] = subtype
    if bucket != "bag":
        out["bag_type"] = None
    elif subtype and subtype in SUBTYPES.get("bag", frozenset()):
        out["bag_type"] = subtype
    if out.get("pattern") != "animal":
        out["pattern_detail"] = None
    if out.get("pattern") in {None, "solid"}:
        out["pattern_scale"] = None
    if out.get("pattern") not in PATTERNS and out.get("pattern") is not None:
        out["pattern"] = None
    detail = out.get("color_detail")
    if detail and COLOR_DETAIL_FAMILIES.get(detail) != out.get("primary_color"):
        out["color_detail"] = None
    if bucket == "other" and subtype in {"gloves", "hair_clip", "headband"}:
        out["length"] = None
    return out


def reconcile_for_bucket(values: dict[str, object], new_bucket: str) -> dict[str, object]:
    """Clear incompatible subtype/fields when the user changes category. Do not guess subtype."""
    next_values = dict(values)
    next_values["engine_bucket"] = new_bucket
    subtype = next_values.get("subcategory") if isinstance(next_values.get("subcategory"), str) else None
    if not subtype_allowed(new_bucket, subtype):
        next_values["subcategory"] = None
        next_values["shoe_type"] = None
        next_values["bag_type"] = None
    return apply_bucket_field_rules(next_values)


def pattern_detail_allowed(pattern: str | None, detail: str | None) -> bool:
    if not detail:
        return True
    return pattern == "animal" and detail in PATTERN_DETAILS
