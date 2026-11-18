"""Structured professional fashion knowledge schemas."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class KnowledgeItem(BaseModel):
    """Single structured knowledge entry."""

    id: str
    name: str
    description: str = ""
    tags: list[str] = Field(default_factory=list)


class StyleProfileKnowledge(BaseModel):
    """Structured profile for one fashion style."""

    id: str
    name: str
    history: str = ""
    core_principles: list[str] = Field(default_factory=list)
    typical_silhouettes: list[str] = Field(default_factory=list)
    typical_garments: list[str] = Field(default_factory=list)
    typical_colors: list[str] = Field(default_factory=list)
    typical_fabrics: list[str] = Field(default_factory=list)
    accessories: list[str] = Field(default_factory=list)
    shoes: list[str] = Field(default_factory=list)
    common_mistakes: list[str] = Field(default_factory=list)
    when_appropriate: list[str] = Field(default_factory=list)
    when_inappropriate: list[str] = Field(default_factory=list)
    mixing_rules: list[str] = Field(default_factory=list)
    compatible_styles: list[str] = Field(default_factory=list)


class FabricKnowledge(BaseModel):
    """Structured profile for one fabric or material."""

    id: str
    name: str
    seasons: list[str] = Field(default_factory=list)
    luxury_perception: str = ""
    occasions: list[str] = Field(default_factory=list)
    layering_compatible: list[str] = Field(default_factory=list)
    texture_pairings: list[str] = Field(default_factory=list)
    care_considerations: list[str] = Field(default_factory=list)


class DressCodeKnowledge(BaseModel):
    """Structured dress code definition."""

    id: str
    name: str
    formality_level: int = Field(default=5, ge=1, le=10)
    acceptable_garments: list[str] = Field(default_factory=list)
    forbidden_garments: list[str] = Field(default_factory=list)
    acceptable_shoes: list[str] = Field(default_factory=list)
    accessories: list[str] = Field(default_factory=list)
    practical_rules: list[str] = Field(default_factory=list)


class ProfessionalKnowledgeModule(BaseModel):
    """Complete data-driven fashion knowledge module."""

    module_id: str
    name: str
    concepts: list[KnowledgeItem] = Field(default_factory=list)
    principles: list[KnowledgeItem] = Field(default_factory=list)
    practical_rules: list[KnowledgeItem] = Field(default_factory=list)
    evaluation_rules: list[KnowledgeItem] = Field(default_factory=list)
    examples: list[KnowledgeItem] = Field(default_factory=list)
    exceptions: list[KnowledgeItem] = Field(default_factory=list)
    styles: list[StyleProfileKnowledge] = Field(default_factory=list)
    fabrics: list[FabricKnowledge] = Field(default_factory=list)
    dress_codes: list[DressCodeKnowledge] = Field(default_factory=list)
    enabled: bool = True
    future_capability: bool = False


class RetrievedKnowledgeSlice(BaseModel):
    """Relevant subset of one module for a specific request."""

    module_id: str
    name: str
    concepts: list[KnowledgeItem] = Field(default_factory=list)
    principles: list[KnowledgeItem] = Field(default_factory=list)
    practical_rules: list[KnowledgeItem] = Field(default_factory=list)
    evaluation_rules: list[KnowledgeItem] = Field(default_factory=list)
    examples: list[KnowledgeItem] = Field(default_factory=list)
    exceptions: list[KnowledgeItem] = Field(default_factory=list)
    styles: list[StyleProfileKnowledge] = Field(default_factory=list)
    fabrics: list[FabricKnowledge] = Field(default_factory=list)
    dress_codes: list[DressCodeKnowledge] = Field(default_factory=list)


class KnowledgeModuleSummary(BaseModel):
    """Compact module summary for prompt injection."""

    module_id: str
    name: str
    principle_names: list[str] = Field(default_factory=list)
    rule_names: list[str] = Field(default_factory=list)


class AppliedFashionPrinciple(BaseModel):
    """A fashion principle applied during outfit reasoning."""

    module_id: str
    principle: str


class KnowledgeEvaluationContext(BaseModel):
    """Context passed to knowledge modules during evaluation."""

    user_message: str = ""
    occasion: str | None = None
    season: str | None = None
    style: str | None = None
    creativity_level: int | None = None
    candidate_colors: tuple[str, ...] = ()
    candidate_materials: tuple[str, ...] = ()
    candidate_styles: tuple[str, ...] = ()
    candidate_categories: tuple[str, ...] = ()
    styling_target_date: date | None = None


class SilhouetteRule(BaseModel):
    """Formal silhouette balance rule for a style archetype."""

    id: str
    name: str
    architectural_rule: str
    description: str = ""
    balance_type: str = ""
    cues: list[str] = Field(default_factory=list)


class ColorHarmonyRule(BaseModel):
    """Color harmony rule grounded in color theory."""

    id: str
    name: str
    architectural_rule: str
    harmony_type: str = ""
    description: str = ""
    palette_cues: list[str] = Field(default_factory=list)


class TexturePairingRule(BaseModel):
    """Texture pairing rule for fabric and finish balance."""

    id: str
    name: str
    architectural_rule: str
    description: str = ""
    preferred_pairings: list[str] = Field(default_factory=list)
    avoid_pairings: list[str] = Field(default_factory=list)


class OccasionMatchingRule(BaseModel):
    """Occasion appropriateness rule for a style archetype."""

    id: str
    name: str
    architectural_rule: str
    appropriate_occasions: list[str] = Field(default_factory=list)
    inappropriate_occasions: list[str] = Field(default_factory=list)
    description: str = ""


class StyleArchetypeOntology(BaseModel):
    """Authoritative style archetype with formal fashion rules."""

    id: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    authoritative_sources: list[str] = Field(default_factory=list)
    silhouette_rules: list[SilhouetteRule] = Field(default_factory=list)
    color_harmony_rules: list[ColorHarmonyRule] = Field(default_factory=list)
    texture_pairing_rules: list[TexturePairingRule] = Field(default_factory=list)
    occasion_matching_rules: list[OccasionMatchingRule] = Field(default_factory=list)


class FashionTrendReport(BaseModel):
    """Structured seasonal trend intelligence."""

    season: str
    color_trends: list[str] = Field(default_factory=list)
    key_silhouettes: list[str] = Field(default_factory=list)
    must_have_items: list[str] = Field(default_factory=list)
    mood: str = ""
    source: str = ""
    summary: str = ""
    fetched_at: str = ""


class FashionKnowledgeBundle(BaseModel):
    """Targeted knowledge retrieved for one reasoning request."""

    retrieved_slices: list[RetrievedKnowledgeSlice] = Field(default_factory=list)
    modules: list[KnowledgeModuleSummary] = Field(default_factory=list)
    principles: list[AppliedFashionPrinciple] = Field(default_factory=list)
    style_archetype: StyleArchetypeOntology | None = None
    trend_reports: list[FashionTrendReport] = Field(default_factory=list)
