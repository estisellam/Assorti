"""Structured fashion metadata for clothing items."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ScoredValue(BaseModel):
    """Attribute value with model confidence."""

    value: str
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class GarmentFashionMetadata(BaseModel):
    """Rich fashion metadata extracted once at upload time."""

    schema_version: str = "v2"
    engine_bucket: str | None = None
    scene_type: str | None = None
    field_confidence: dict[str, float] = Field(default_factory=dict)
    perceptual_hash: str | None = None
    display_name: str | None = None
    image_variants: dict[str, str] = Field(default_factory=dict)
    possible_duplicate_item_id: str | None = None
    category: str | None = None
    subcategory: str | None = None
    shoe_type: str | None = None
    heel_category: str | None = None
    primary_color: str | None = None
    color_detail: str | None = None
    secondary_colors: list[str] = Field(default_factory=list)
    accent_colors: list[str] = Field(default_factory=list)
    color_distribution: dict[str, int] = Field(default_factory=dict)
    pattern: str | None = None
    pattern_detail: str | None = None
    pattern_scale: str | None = None
    material: str | None = None
    texture: str | None = None
    layer_role: str | None = None
    silhouette: str | None = None
    fit: str | None = None
    length: str | None = None
    sleeve_length: str | None = None
    neckline: str | None = None
    closure_type: str | None = None
    heel_height: str | None = None
    toe_shape: str | None = None
    bag_type: str | None = None
    jewelry_type: str | None = None
    style_profiles: list[ScoredValue] = Field(default_factory=list)
    suitable_seasons: list[str] = Field(default_factory=list)
    temperature_suitability: list[str] = Field(default_factory=list)
    occasions: list[str] = Field(default_factory=list)
    color_temperature: str | None = None
    brightness: str | None = None
    saturation: str | None = None
    contrast: str | None = None
    formality_score: int | None = Field(default=None, ge=1, le=10)
    statement_piece: bool = False
    boldness_score: int | None = Field(default=None, ge=1, le=10)
    versatility: str | None = None
    compatibility_hints: list[str] = Field(default_factory=list)
    layering_compatible: bool = True
    analyzed_at: str | None = None
    analysis_model: str | None = None
    analysis_provider: str | None = None
    vision_prompt_version: str | None = None
    vision_raw: dict[str, object] | None = None
    initial_prediction: dict[str, object] | None = None
    corrected_fields: list[str] = Field(default_factory=list)
    confirmed_at: str | None = None
    user_corrected: bool = False
    correction_diff: dict[str, dict[str, object | None]] = Field(default_factory=dict)
    prior_confirmed: dict[str, object] | None = None
    label_source: str | None = None

    def top_style(self) -> str | None:
        if not self.style_profiles:
            return None
        ranked = sorted(self.style_profiles, key=lambda entry: entry.confidence, reverse=True)
        return ranked[0].value.replace(" ", "_")

    def matches_occasion(self, occasion: str | None) -> bool:
        if not occasion:
            return True
        normalized = occasion.strip().lower().replace("_", " ")
        if not self.occasions:
            return True
        return any(normalized in entry.lower().replace("_", " ") for entry in self.occasions)

    def matches_season(self, season: str | None) -> bool:
        if not season:
            return True
        normalized = season.strip().lower().replace("autumn", "fall").replace(" ", "_")
        if not self.suitable_seasons:
            return True
        seasons = {
            entry.strip().lower().replace("autumn", "fall").replace(" ", "_").replace("-", "_")
            for entry in self.suitable_seasons
        }
        if "all_season" in seasons:
            return True
        return normalized in seasons

    def matches_style(self, style: str | None) -> bool:
        if not style:
            return True
        normalized = style.strip().lower().replace("_", " ")
        if not self.style_profiles:
            return False
        return any(
            normalized in entry.value.lower().replace("_", " ")
            for entry in self.style_profiles
        )

    def style_confidence_for(self, style: str | None) -> float | None:
        """Return metadata confidence for a requested style, or None when unknown."""
        if not style or not self.style_profiles:
            return None
        normalized = style.strip().lower().replace("_", " ")
        best: float | None = None
        for entry in self.style_profiles:
            entry_style = entry.value.lower().replace("_", " ")
            if normalized in entry_style or entry_style in normalized:
                best = max(best or 0.0, entry.confidence)
        return best


PREDICTION_SNAPSHOT_KEYS = (
    "engine_bucket",
    "subcategory",
    "shoe_type",
    "bag_type",
    "heel_category",
    "primary_color",
    "secondary_colors",
    "color_distribution",
    "color_detail",
    "pattern",
    "pattern_detail",
    "material",
    "texture",
    "layer_role",
    "pattern_scale",
    "fit",
    "length",
    "sleeve_length",
    "neckline",
    "scene_type",
)


def snapshot_prediction(metadata: GarmentFashionMetadata) -> dict[str, object]:
    """Normalized fields at analysis time. Used as the training/eval baseline."""
    dumped = metadata.model_dump(mode="json")
    snapshot: dict[str, object] = {}
    for key in PREDICTION_SNAPSHOT_KEYS:
        value = dumped.get(key)
        if value in ([], {}, None):
            snapshot[key] = None
        else:
            snapshot[key] = value
    return snapshot


def diff_prediction_fields(
    initial: dict[str, object] | None,
    confirmed: GarmentFashionMetadata,
) -> list[str]:
    if not initial:
        return []
    current = snapshot_prediction(confirmed)
    return [key for key in PREDICTION_SNAPSHOT_KEYS if not _missing_legacy_baseline(initial, key) and initial.get(key) != current.get(key)]


def _missing_legacy_baseline(initial: dict[str, object], key: str) -> bool:
    # Older v2 snapshots did not capture these attributes; absence is not
    # evidence that an AI prediction was corrected. Preserve those records.
    return key in {"texture", "layer_role", "pattern_scale"} and key not in initial


def prediction_correction_diff(
    initial: dict[str, object] | None,
    confirmed: GarmentFashionMetadata,
) -> dict[str, dict[str, object | None]]:
    if not initial:
        return {}
    current = snapshot_prediction(confirmed)
    diff: dict[str, dict[str, object | None]] = {}
    for key in PREDICTION_SNAPSHOT_KEYS:
        if _missing_legacy_baseline(initial, key):
            continue
        before = initial.get(key)
        after = current.get(key)
        if before in ([], {}, None):
            before = None
        if after in ([], {}, None):
            after = None
        if before != after:
            diff[key] = {"before": before, "after": after}
    return diff


def resolve_label_source(
    *,
    initial: dict[str, object] | None,
    vision_raw: dict[str, object] | None,
    analysis_model: str | None,
    user_corrected: bool,
) -> str:
    """ai_confirmed | ai_corrected | human_manual. Never treat null Vision as accepted AI."""
    had_vision = bool(vision_raw) or (
        bool(initial)
        and analysis_model not in {"legacy_fields", "image_decode_failed", "unavailable", "", None}
    )
    if not had_vision:
        return "human_manual"
    return "ai_corrected" if user_corrected else "ai_confirmed"
