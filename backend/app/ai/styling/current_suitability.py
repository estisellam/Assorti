"""Judge whether a garment fits the request in front of Adèle right now.

Stored season and occasion tags are hints from upload. They are not a verdict.
A blazer labeled work can be right for dinner. A wool coat labeled summer is
still wrong on a hot day. Weight, cut, and formality decide.
"""

from __future__ import annotations

from app.ai.recommendation.metadata_resolver import resolve_garment_metadata
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.wardrobe_context import WardrobeItemContext

_OCCASION_FORMALITY: tuple[tuple[str, int], ...] = (
    ("black tie", 10),
    ("black_tie", 10),
    ("wedding", 9),
    ("formal", 9),
    ("gala", 9),
    ("interview", 7),
    ("office", 7),
    ("business", 7),
    ("cocktail", 7),
    ("evening", 7),
    ("work", 7),
    ("dinner", 6),
    ("date", 6),
    ("party", 5),
    ("smart casual", 5),
    ("travel", 4),
    ("vacation", 4),
    ("weekend", 3),
    ("everyday", 3),
    ("casual", 3),
    ("school", 3),
    ("gym", 2),
    ("beach", 2),
)

_HEBREW_OCCASION: tuple[tuple[str, str], ...] = (
    ("חתונה", "wedding"),
    ("משרד", "work"),
    ("עבודה", "work"),
    ("דייט", "date"),
    ("ערב", "evening"),
    ("יומיום", "everyday"),
    ("טיול", "travel"),
    ("חוף", "beach"),
    ("חדר כושר", "gym"),
)

_COLD_TOKENS = (
    "wool",
    "cashmere",
    "fleece",
    "tweed",
    "chunky knit",
    "fuzzy",
    "quilted",
    "turtleneck",
    "coat",
    "parka",
    "puffer",
    "sweater",
    "cardigan",
)
_HOT_TOKENS = (
    "linen",
    "mesh",
    "shorts",
    "sandal",
    "sleeveless",
    "slide",
    "tank",
    "camisole",
)
_MILD_TOKENS = (
    "denim",
    "cotton",
    "jersey",
    "silk",
    "satin",
    "leather",
    "shirt",
    "blouse",
    "trouser",
)

_FORMALITY_HINTS: tuple[tuple[tuple[str, ...], int], ...] = (
    (("gown", "tuxedo", "black tie"), 9),
    (("blazer", "heel", "pump", "midi dress", "shirt dress", "loafer"), 7),
    (("coat", "trench", "parka"), 5),
    (("t shirt", "tee", "hoodie", "sneaker", "shorts", "tank", "slide", "sandal"), 2),
    (("shirt", "blouse", "trousers", "skirt", "chino"), 5),
    (("jeans", "denim"), 3),
)

_SEASON_SCORE: dict[tuple[str, str], float] = {
    ("hot", "summer"): 2.5,
    ("hot", "spring"): 2.0,
    ("hot", "fall"): 0.75,
    ("hot", "winter"): -1.5,
    ("cold", "winter"): 2.5,
    ("cold", "fall"): 2.0,
    ("cold", "spring"): 0.75,
    ("cold", "summer"): -1.5,
    ("mild", "spring"): 2.5,
    ("mild", "fall"): 2.5,
    ("mild", "summer"): 1.75,
    ("mild", "winter"): 1.0,
}

_ATHLETIC = ("sneaker", "hoodie", "shorts", "slide", "trainer", "sweatpant", "gym")


def refine_classification(metadata: GarmentFashionMetadata) -> GarmentFashionMetadata:
    """Fill formality, seasons, and occasions only where the model left them blank."""
    text = _visual_text(metadata)
    updates: dict[str, object] = {}
    formality = metadata.formality_score
    if formality is None:
        formality = _infer_formality(text)
        if formality is not None:
            updates["formality_score"] = formality
    if not metadata.suitable_seasons:
        seasons = _seasons_for_weight(_weight(text))
        if seasons:
            updates["suitable_seasons"] = seasons
    if not metadata.occasions and formality is not None:
        updates["occasions"] = _occasions_for_formality(formality)
    if not updates:
        return metadata
    return metadata.model_copy(update=updates)


def occasion_fit(item: WardrobeItemContext, occasion: str | None) -> float:
    """How suitable this piece is for the occasion being asked about now."""
    target = _target_formality(occasion)
    if target is None:
        return 0.0
    metadata = resolve_garment_metadata(item)
    text = _item_text(item, metadata)
    if _is_athletic(text) and target >= 8:
        return -1.75
    garment = metadata.formality_score
    inferred = _infer_formality(text)
    # Derived scores are a category default. A named loafer or heel is more specific.
    if garment is None or (inferred is not None and item.fashion_metadata is None):
        garment = inferred
    if garment is None:
        if metadata.occasions and metadata.matches_occasion(occasion):
            return 1.5
        return 0.0
    distance = abs(garment - target)
    if distance <= 1:
        score = 3.0
    elif distance == 2:
        score = 1.75
    elif distance == 3:
        score = 0.4
    else:
        score = -1.5
    if metadata.occasions and metadata.matches_occasion(occasion):
        score = min(3.0, score + 0.25)
    return score


def season_fit(item: WardrobeItemContext, season: str | None) -> float:
    """How suitable this piece is for the season being asked about now."""
    requested = _normalize_season(season)
    if requested is None:
        return 0.0
    metadata = resolve_garment_metadata(item)
    weight = _weight(_item_text(item, metadata, include_seasons=False))
    tags = _season_tags(metadata)
    if weight == "unknown" and ("all_season" in tags or not tags):
        weight = "mild" if "all_season" in tags else "unknown"
    if weight == "unknown":
        if requested in tags:
            return 2.5
        if _adjacent(requested, tags):
            return 1.25
        return -1.0 if tags else 0.0
    return _SEASON_SCORE[(weight, requested)]


def _occasions_for_formality(formality: int) -> list[str]:
    if formality <= 3:
        return ["casual", "everyday"]
    if formality <= 6:
        return ["casual", "everyday", "work"]
    if formality <= 8:
        return ["work", "evening"]
    return ["formal", "evening"]


def _seasons_for_weight(weight: str) -> list[str]:
    if weight == "hot":
        return ["summer", "spring"]
    if weight == "cold":
        return ["winter", "fall"]
    if weight == "mild":
        return ["all_season"]
    return []


def _infer_formality(text: str) -> int | None:
    """Longer phrases win, so a t-shirt is not read as a dress shirt."""
    padded = f" {_plain(text)} "
    ranked = sorted(
        ((token, score) for tokens, score in _FORMALITY_HINTS for token in tokens),
        key=lambda pair: len(pair[0]),
        reverse=True,
    )
    for token, score in ranked:
        if f" {token} " in padded or f" {token}s " in padded:
            return score
    return None


def _weight(text: str) -> str:
    padded = f" {_plain(text)} "
    if any(f" {token} " in padded or f" {token}" in padded for token in _COLD_TOKENS):
        return "cold"
    if any(token in padded for token in _HOT_TOKENS):
        return "hot"
    if any(token in padded for token in _MILD_TOKENS):
        return "mild"
    return "unknown"


def _plain(text: str) -> str:
    return text.replace("_", " ").replace("-", " ")


def _target_formality(occasion: str | None) -> int | None:
    if not occasion:
        return None
    normalized = occasion.strip().lower().replace("_", " ")
    for hebrew, english in _HEBREW_OCCASION:
        if hebrew in occasion:
            normalized = english
            break
    for key, value in _OCCASION_FORMALITY:
        if key in normalized:
            return value
    return None


def _normalize_season(season: str | None) -> str | None:
    if not season:
        return None
    normalized = season.strip().lower().replace("autumn", "fall").replace(" ", "_")
    if normalized in {"summer", "winter", "spring", "fall"}:
        return normalized
    return None


def _season_tags(metadata: GarmentFashionMetadata) -> set[str]:
    tags: set[str] = set()
    for entry in metadata.suitable_seasons:
        token = entry.strip().lower().replace("autumn", "fall")
        token = token.replace(" ", "_").replace("-", "_")
        if token == "all":
            token = "all_season"
        tags.add(token)
    return tags


def _adjacent(requested: str, tags: set[str]) -> bool:
    neighbors = {
        "spring": {"summer", "fall"},
        "summer": {"spring"},
        "fall": {"summer", "winter"},
        "winter": {"fall"},
    }
    return bool(tags.intersection(neighbors.get(requested, set())))


def _is_athletic(text: str) -> bool:
    return any(token in text for token in _ATHLETIC)


def _visual_text(metadata: GarmentFashionMetadata) -> str:
    values = (
        metadata.engine_bucket,
        metadata.subcategory,
        metadata.material,
        metadata.texture,
        metadata.sleeve_length,
        metadata.length,
        metadata.shoe_type,
        metadata.layer_role,
    )
    return _plain(" ".join(str(value).lower() for value in values if value))


def _item_text(
    item: WardrobeItemContext,
    metadata: GarmentFashionMetadata,
    *,
    include_seasons: bool = True,
) -> str:
    values: list[str] = [
        item.name,
        item.category,
        metadata.subcategory or "",
        metadata.material or "",
        metadata.texture or "",
        metadata.sleeve_length or "",
        metadata.length or "",
        metadata.shoe_type or "",
        metadata.engine_bucket or "",
    ]
    if include_seasons:
        values.extend(metadata.suitable_seasons)
    visible = " ".join(part.lower() for part in values if part)
    return visible.replace("-", " ").replace("_", " ")
