"""Canonical garment semantics shared by structural and soft outfit reasoning."""

from __future__ import annotations

from dataclasses import dataclass

from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.recommendation.metadata_resolver import resolve_garment_metadata
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.styling.garment_vocab import default_layer_role


@dataclass(frozen=True)
class GarmentSemantics:
    """Facts used by outfit assembly; all values originate in canonical metadata."""

    slot: str
    subtype: str | None
    layer_role: str | None
    pattern: str | None
    pattern_scale: str | None
    material: str | None
    texture: str | None
    fit: str | None
    layer_capabilities: frozenset[str]


_BASE_SUBTYPES = frozenset({"t_shirt", "tank", "camisole", "crop_top", "bodysuit"})
_FOUNDATION_SUBTYPES = frozenset({"shirt", "blouse", "polo", "tunic"})
_MID_SUBTYPES = frozenset({"sweater", "cardigan", "hoodie", "vest", "overshirt"})
_OUTER_SUBTYPES = frozenset({"blazer", "jacket", "denim_jacket", "leather_jacket", "coat", "trench"})
_BULKY_MID_SUBTYPES = frozenset({"hoodie", "chunky_sweater"})
_STRUCTURED_OUTER_SUBTYPES = frozenset({"blazer", "jacket", "denim_jacket", "leather_jacket", "trench"})


def resolve_garment_semantics(item: WardrobeItemContext) -> GarmentSemantics:
    """Resolve semantic fields without guessing new properties from display names."""
    metadata = resolve_garment_metadata(item)
    slot = engine_bucket(item.category, item.name, metadata=metadata)
    subtype = metadata.subcategory or metadata.shoe_type or metadata.bag_type
    layer_role = metadata.layer_role or default_layer_role(bucket=slot, subtype=subtype)
    capabilities = _layer_capabilities(slot=slot, subtype=subtype, layer_role=layer_role)
    return GarmentSemantics(
        slot=slot,
        subtype=subtype,
        layer_role=layer_role,
        pattern=metadata.pattern,
        pattern_scale=metadata.pattern_scale,
        material=metadata.material,
        texture=metadata.texture,
        fit=metadata.silhouette or metadata.fit,
        layer_capabilities=capabilities,
    )


def _layer_capabilities(
    *,
    slot: str,
    subtype: str | None,
    layer_role: str | None,
) -> frozenset[str]:
    """Semantic layer abilities from canonical metadata only."""
    caps: set[str] = set()
    if slot == "dress":
        caps.add("one_piece_base")
    elif slot == "top":
        if subtype in _BASE_SUBTYPES:
            caps.add("base")
        if subtype in _FOUNDATION_SUBTYPES:
            caps.update({"base", "standalone"})
        if subtype in _MID_SUBTYPES:
            caps.add("mid")
        if subtype in _OUTER_SUBTYPES:
            caps.add("outer")
    elif slot == "outer":
        if subtype in _MID_SUBTYPES:
            caps.add("mid")
        caps.add("outer")

    if layer_role == "base":
        caps.add("base")
    elif layer_role == "mid":
        caps.add("mid")
    elif layer_role == "outer":
        caps.add("outer")
    elif layer_role == "standalone":
        caps.add("standalone")

    if not caps and slot == "top":
        caps.add("standalone")
    return frozenset(caps)


def can_layer_over(inner: GarmentSemantics, outer: GarmentSemantics) -> bool:
    """Return whether two core garments form a deliberate layer relationship."""
    if inner.slot == "dress":
        return bool(outer.layer_capabilities & {"mid", "outer"})
    if inner.slot not in {"top", "outer"}:
        return False
    if "mid" in inner.layer_capabilities and "outer" in outer.layer_capabilities:
        return inner.subtype != outer.subtype
    if "base" not in inner.layer_capabilities:
        return False
    if not outer.layer_capabilities & {"mid", "outer"}:
        return False
    if inner.subtype == outer.subtype:
        return False
    if inner.subtype in _BULKY_MID_SUBTYPES and outer.subtype in _BULKY_MID_SUBTYPES:
        return False
    return True


def layered_pair_is_compatible(left: GarmentSemantics, right: GarmentSemantics) -> bool:
    """Allow deliberate layered pairs regardless of broad bucket labels."""
    return can_layer_over(left, right) or can_layer_over(right, left)


def layered_top_pair_is_compatible(left: GarmentSemantics, right: GarmentSemantics) -> bool:
    """Backward-compatible helper for existing callers."""
    if left.slot != "top" or right.slot != "top":
        return False
    return layered_pair_is_compatible(left, right)


def dress_layer_is_compatible(dress: GarmentSemantics, layer: GarmentSemantics) -> bool:
    return dress.slot == "dress" and can_layer_over(dress, layer)


def structural_layer_violations(pieces: tuple[WardrobeItemContext, ...]) -> tuple[str, ...]:
    """Reject conflicting top layers while keeping valid fashion layering possible."""
    semantics = [resolve_garment_semantics(item) for item in pieces]
    tops = [item for item in semantics if item.slot == "top"]
    dresses = [item for item in semantics if item.slot == "dress"]
    reasons: list[str] = []

    if len(dresses) > 1:
        reasons.append("duplicate_dresses")

    if dresses:
        dress = dresses[0]
        for top in tops:
            if not dress_layer_is_compatible(dress, top):
                reasons.append("dress_with_top")

    if len(tops) > 1:
        compatible_edges = 0
        for index, left in enumerate(tops):
            for right in tops[index + 1 :]:
                if layered_top_pair_is_compatible(left, right):
                    compatible_edges += 1
        if compatible_edges < len(tops) - 1:
            reasons.append("incompatible_top_layers")

    if _too_many_heavy_layers(semantics):
        reasons.append("too_many_heavy_layers")
    return tuple(dict.fromkeys(reasons))


def _too_many_heavy_layers(semantics: list[GarmentSemantics]) -> bool:
    mid_or_outer = [
        item
        for item in semantics
        if item.layer_capabilities & {"mid", "outer"}
        and (
            item.subtype in _BULKY_MID_SUBTYPES
            or item.material in {"wool", "leather"}
            or item.texture in {"chunky_knit", "quilted", "fuzzy"}
            or item.fit == "oversized"
        )
    ]
    return len(mid_or_outer) >= 3


def outfit_semantic_score(pieces: tuple[WardrobeItemContext, ...]) -> dict[str, float]:
    """Small, explainable soft scores for known fashion evidence only."""
    semantics = [resolve_garment_semantics(item) for item in pieces]
    scores: dict[str, float] = {}
    layer_pairs = 0
    for index, left in enumerate(semantics):
        for right in semantics[index + 1 :]:
            if layered_pair_is_compatible(left, right):
                layer_pairs += 1
    if layer_pairs:
        scores["layering"] = min(1.0, 0.45 + layer_pairs * 0.25)

    patterned = [item for item in semantics if item.pattern and item.pattern != "solid"]
    if len(patterned) == 1:
        scores["pattern_balance"] = 0.3
    elif len(patterned) == 2:
        scales = {item.pattern_scale for item in patterned}
        scores["pattern_balance"] = 0.15 if "subtle" in scales else -0.45
    elif len(patterned) > 2:
        scores["pattern_balance"] = -0.75

    materials = {item.material for item in semantics if item.material}
    textures = {item.texture for item in semantics if item.texture}
    if {"knit", "denim"}.issubset(materials) or {"structured", "smooth"}.issubset(textures):
        scores["texture_harmony"] = 0.55
    elif {"silk", "wool"}.issubset(materials) or {"satin", "knit"}.issubset(materials):
        scores["texture_harmony"] = 0.45
    elif len(textures) >= 2 or len(materials) >= 2:
        scores["texture_harmony"] = 0.22

    fits = {item.fit for item in semantics if item.fit}
    if ("oversized" in fits or "relaxed" in fits) and ("fitted" in fits or "slim" in fits):
        scores["silhouette_balance"] = 0.5
    elif ("regular" in fits or "structured" in textures) and ("fitted" in fits or "slim" in fits):
        scores["silhouette_balance"] = 0.22
    elif len(semantics) >= 2 and len(fits) == 1 and "oversized" in fits:
        scores["silhouette_balance"] = -0.25
    return scores


def semantic_reason_tags(pieces: tuple[WardrobeItemContext, ...]) -> tuple[str, ...]:
    """User-facing explanation hooks backed by known metadata."""
    scores = outfit_semantic_score(pieces)
    tags: list[str] = []
    if scores.get("layering", 0) > 0:
        tags.append("layering")
    if scores.get("pattern_balance", 0) > 0:
        tags.append("pattern_balance")
    if scores.get("texture_harmony", 0) > 0:
        tags.append("texture_harmony")
    if scores.get("silhouette_balance", 0) > 0:
        tags.append("silhouette_balance")
    return tuple(tags)
