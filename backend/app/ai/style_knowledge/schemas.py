"""Structured models for internal fashion knowledge assets."""

from pydantic import BaseModel, Field


class StyleProfile(BaseModel):
    """Structured definition of a fashion style profile."""

    id: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    preferred_colors: list[str] = Field(default_factory=list)
    preferred_categories: list[str] = Field(default_factory=list)
    preferred_materials: list[str] = Field(default_factory=list)
    preferred_silhouettes: list[str] = Field(default_factory=list)
    preferred_occasions: list[str] = Field(default_factory=list)
    preferred_layering: list[str] = Field(default_factory=list)
    styling_guidelines: list[str] = Field(default_factory=list)
    acceptable_creativity_min: int = Field(default=1, ge=1, le=5)
    acceptable_creativity_max: int = Field(default=5, ge=1, le=5)
    style_conflicts: list[str] = Field(default_factory=list)
    description: str = ""


class ColorHarmonyGroup(BaseModel):
    """Authoritative color harmony group used by the recommendation engine."""

    id: str
    name: str
    colors: list[str] = Field(default_factory=list)
    pairings: list[list[str]] = Field(default_factory=list)
    guidance: str = ""


class OutfitCompositionRule(BaseModel):
    """Application-defined outfit composition rule."""

    id: str
    name: str
    required_categories: list[str] = Field(default_factory=list)
    optional_categories: list[str] = Field(default_factory=list)
    description: str = ""


class CompatibilityRule(BaseModel):
    """Compatibility rule applied when generating outfit candidates."""

    id: str
    name: str
    rule: str
    severity: str


class DressCodeRule(BaseModel):
    """Dress code guidance for occasion-aware recommendations."""

    id: str
    name: str
    allowed_categories: list[str] = Field(default_factory=list)
    avoid_categories: list[str] = Field(default_factory=list)
    guidance: str = ""


class SeasonalRule(BaseModel):
    """Seasonal styling guidance."""

    id: str
    name: str
    preferred_layers: list[str] = Field(default_factory=list)
    preferred_materials: list[str] = Field(default_factory=list)
    palette: list[str] = Field(default_factory=list)
    guidance: str = ""


class StyleKnowledgeSnapshot(BaseModel):
    """Summarized fashion knowledge for prompt and context assembly."""

    style_profiles: list[StyleProfile] = Field(default_factory=list)
    color_harmonies: list[ColorHarmonyGroup] = Field(default_factory=list)
    outfit_rules: list[OutfitCompositionRule] = Field(default_factory=list)
    compatibility_rules: list[CompatibilityRule] = Field(default_factory=list)
    dress_codes: list[DressCodeRule] = Field(default_factory=list)
    seasonal_rules: list[SeasonalRule] = Field(default_factory=list)
