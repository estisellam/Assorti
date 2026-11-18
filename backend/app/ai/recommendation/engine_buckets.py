"""Unified engine bucket taxonomy for outfit search and evaluation."""

from __future__ import annotations

ENGINE_BUCKETS: frozenset[str] = frozenset(
    {
        "dress",
        "top",
        "bottom",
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

CORE_BUCKETS: frozenset[str] = frozenset({"dress", "top", "bottom"})

# Exclusive apparel/accessory buckets: at most one item per outfit (jewelry may layer).
EXCLUSIVE_BUCKETS: frozenset[str] = frozenset(
    {
        "dress",
        "top",
        "bottom",
        "shoe",
        "outer",
        "bag",
        "belt",
        "scarf",
        "hat",
        "watch",
        "sunglasses",
    }
)

OPTIONAL_BUCKETS: tuple[str, ...] = (
    "shoe",
    "outer",
    "bag",
    "belt",
    "scarf",
    "jewelry",
    "hat",
    "watch",
    "sunglasses",
)

ACCESSORY_BUCKETS: frozenset[str] = frozenset(
    {"bag", "belt", "scarf", "jewelry", "hat", "watch", "sunglasses"}
)

# Conversation / UI slot names mapped to engine buckets.
SLOT_TO_BUCKET: dict[str, str] = {
    "dress": "dress",
    "jumpsuit": "dress",
    "top": "top",
    "bottom": "bottom",
    "shoes": "shoe",
    "outerwear": "outer",
    "layering": "outer",
    "bag": "bag",
    "belt": "belt",
    "jewelry": "jewelry",
    "scarf": "scarf",
    "hat": "hat",
    "watch": "watch",
    "sunglasses": "sunglasses",
}

BUCKET_TO_SLOT: dict[str, str] = {
    "dress": "dress",
    "top": "top",
    "bottom": "bottom",
    "shoe": "shoes",
    "outer": "outerwear",
    "bag": "bag",
    "belt": "belt",
    "jewelry": "jewelry",
    "scarf": "scarf",
    "hat": "hat",
    "watch": "watch",
    "sunglasses": "sunglasses",
}

# First matching rule wins. Core apparel is classified before accessory tokens so
# names like "Wrap Skirt" map to bottom (not scarf) and "Shirt Dress" to dress.
_BUCKET_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("shoe", ("shoe", "sneaker", "loafer", "boot", "heel", "slide", "pump", "flat", "sandal", "footwear")),
    ("sunglasses", ("sunglasses", "eyewear")),
    ("watch", ("watch", "timepiece")),
    ("hat", ("hat", "cap", "beanie", "fedora", "beret", "headwear")),
    ("dress", ("dress", "gown", "jumpsuit", "romper")),
    ("bottom", ("skirt", "pant", "trouser", "jean", "shorts", "bottom")),
    ("outer", ("blazer", "jacket", "coat", "outer", "trench", "cardigan", "parka", "overcoat", "gilet", "vest")),
    ("top", ("top", "shirt", "blouse", "tee", "knit", "sweater", "camisole", "tank")),
    ("belt", ("belt",)),
    ("bag", ("bag", "handbag", "tote", "clutch", "crossbody", "purse", "backpack", "satchel")),
    ("jewelry", ("jewelry", "jewellery", "necklace", "earring", "bracelet", "ring", "brooch", "pendant")),
    ("scarf", ("scarf", "shawl", "wrap", "stole")),
)


def engine_bucket(
    category: str,
    name: str | None = None,
    metadata: object | None = None,
) -> str:
    """Map a garment category and name to a single engine bucket.

    Resolver order:
    1. confirmed/normalized metadata.engine_bucket when it is a known bucket
    2. category + name token heuristics (legacy items)
    """
    if metadata is not None and not isinstance(metadata, dict):
        bucket = getattr(metadata, "engine_bucket", None)
        if isinstance(bucket, str) and bucket.strip().lower() in ENGINE_BUCKETS:
            return bucket.strip().lower()
    if isinstance(metadata, dict):
        raw = metadata.get("engine_bucket")
        if isinstance(raw, str) and raw.strip().lower() in ENGINE_BUCKETS:
            return raw.strip().lower()
    text = f"{category} {name or ''}".lower()
    for bucket, tokens in _BUCKET_RULES:
        if any(token in text for token in tokens):
            return bucket
    # Bare "short" (e.g. "shorts" already handled; "short sleeve" should stay top).
    if "short" in text and "sleeve" not in text and "shirt" not in text:
        return "bottom"
    return "other"


def bucket_for_slot(slot: str) -> str | None:
    """Return the engine bucket targeted by a conversation slot name."""
    return SLOT_TO_BUCKET.get(slot)


def slot_for_bucket(bucket: str, *, category: str = "") -> str:
    """Return the conversation slot name for an engine bucket."""
    if bucket == "dress":
        lowered = category.lower()
        if "jumpsuit" in lowered or "romper" in lowered:
            return "jumpsuit"
        return "dress"
    return BUCKET_TO_SLOT.get(bucket, "primary")


def item_matches_bucket(item_category: str, item_name: str | None, bucket: str) -> bool:
    """Return True when a garment belongs to the requested engine bucket."""
    return engine_bucket(item_category, item_name) == bucket


def item_matches_slot(item_category: str, item_name: str | None, slot: str) -> bool:
    """Return True when a garment can fill the requested outfit slot."""
    bucket = engine_bucket(item_category, item_name)
    target_bucket = bucket_for_slot(slot)
    if target_bucket is not None:
        return bucket == target_bucket
    if slot == "accessory":
        return bucket in ACCESSORY_BUCKETS
    return False


def buckets_in_outfit(categories: list[tuple[str, str | None]]) -> set[str]:
    """Return the set of engine buckets represented by garment category/name pairs."""
    return {engine_bucket(category, name) for category, name in categories}
