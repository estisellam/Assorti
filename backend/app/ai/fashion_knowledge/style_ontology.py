"""Formal style archetype ontology for grounded fashion reasoning."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from app.ai.fashion_knowledge.schemas import StyleArchetypeOntology

ARCHETYPE_DATA_PATH = Path(__file__).resolve().parent / "data" / "style_archetypes.json"


@dataclass(frozen=True)
class ArchetypeAlignmentResult:
    """Outcome of evaluating a candidate against archetype rules."""

    archetype: StyleArchetypeOntology
    applied_rules: list[str] = field(default_factory=list)
    score_adjustment: float = 0.0
    matched_dimensions: list[str] = field(default_factory=list)


def _normalize_token(value: str) -> str:
    return re.sub(r"[\s_\-]+", " ", value.strip().lower())


def _tokenize_blob(*values: str) -> str:
    return " ".join(_normalize_token(value) for value in values if value)


class StyleOntologyRegistry:
    """Loads and resolves formal style archetype rules."""

    def __init__(self, data_path: Path | None = None) -> None:
        self._data_path = data_path or ARCHETYPE_DATA_PATH
        self._archetypes: dict[str, StyleArchetypeOntology] = {}
        self._alias_index: dict[str, str] = {}
        self._loaded = False

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._data_path.open(encoding="utf-8") as handle:
            payload = json.load(handle)
        for entry in payload.get("archetypes", []):
            archetype = StyleArchetypeOntology.model_validate(entry)
            self._archetypes[archetype.id] = archetype
            self._alias_index[_normalize_token(archetype.id)] = archetype.id
            self._alias_index[_normalize_token(archetype.name)] = archetype.id
            for alias in archetype.aliases:
                self._alias_index[_normalize_token(alias)] = archetype.id
        self._loaded = True

    def list_archetypes(self) -> tuple[StyleArchetypeOntology, ...]:
        self._ensure_loaded()
        return tuple(self._archetypes.values())

    def get_archetype(self, style: str | None) -> StyleArchetypeOntology | None:
        if not style:
            return None
        self._ensure_loaded()
        normalized = _normalize_token(style)
        archetype_id = self._alias_index.get(normalized)
        if archetype_id is None:
            for alias, resolved_id in self._alias_index.items():
                if alias in normalized or normalized in alias:
                    archetype_id = resolved_id
                    break
        if archetype_id is None:
            return None
        return self._archetypes.get(archetype_id)

    def architectural_rules_for(self, style: str | None) -> list[str]:
        archetype = self.get_archetype(style)
        if archetype is None:
            return []
        rules: list[str] = []
        for rule_group in (
            archetype.silhouette_rules,
            archetype.color_harmony_rules,
            archetype.texture_pairing_rules,
            archetype.occasion_matching_rules,
        ):
            for rule in rule_group:
                if rule.architectural_rule not in rules:
                    rules.append(rule.architectural_rule)
        return rules

    def evaluate_alignment(
        self,
        *,
        style: str | None,
        colors: tuple[str, ...] = (),
        categories: tuple[str, ...] = (),
        materials: tuple[str, ...] = (),
        occasion: str | None = None,
    ) -> ArchetypeAlignmentResult | None:
        archetype = self.get_archetype(style)
        if archetype is None:
            return None

        applied_rules: list[str] = []
        matched_dimensions: list[str] = []
        score = 0.0

        color_blob = _tokenize_blob(*colors)
        category_blob = _tokenize_blob(*categories)
        material_blob = _tokenize_blob(*materials)
        occasion_norm = _normalize_token(occasion or "")

        for rule in archetype.color_harmony_rules:
            if any(cue in color_blob for cue in rule.palette_cues):
                applied_rules.append(rule.architectural_rule)
                matched_dimensions.append("color_harmony")
                score += 1.25
                break

        for rule in archetype.silhouette_rules:
            if any(cue in category_blob for cue in rule.cues):
                applied_rules.append(rule.architectural_rule)
                matched_dimensions.append("silhouette")
                score += 1.25
                break

        for rule in archetype.texture_pairing_rules:
            preferred_hits = sum(
                1 for texture in rule.preferred_pairings if texture in material_blob
            )
            avoid_hits = sum(
                1 for texture in rule.avoid_pairings if texture in material_blob
            )
            if preferred_hits and avoid_hits == 0:
                applied_rules.append(rule.architectural_rule)
                matched_dimensions.append("texture")
                score += 1.0
            elif avoid_hits:
                score -= 0.75

        for rule in archetype.occasion_matching_rules:
            if not occasion_norm:
                continue
            if any(entry in occasion_norm for entry in rule.appropriate_occasions):
                applied_rules.append(rule.architectural_rule)
                matched_dimensions.append("occasion")
                score += 0.75
                break
            if any(entry in occasion_norm for entry in rule.inappropriate_occasions):
                score -= 1.0

        if not applied_rules:
            applied_rules.append(archetype.silhouette_rules[0].architectural_rule)

        return ArchetypeAlignmentResult(
            archetype=archetype,
            applied_rules=applied_rules,
            score_adjustment=score,
            matched_dimensions=matched_dimensions,
        )

    def format_for_prompt(self, style: str | None) -> str:
        archetype = self.get_archetype(style)
        if archetype is None:
            return ""
        lines = [
            f"Style archetype: {archetype.name}",
            "Architectural rules (cite by name in reasoning):",
        ]
        for rule_name in self.architectural_rules_for(style)[:8]:
            lines.append(f"- {rule_name}")
        if archetype.authoritative_sources:
            lines.append(
                "Sources: " + "; ".join(archetype.authoritative_sources[:2])
            )
        return "\n".join(lines)


@lru_cache(maxsize=1)
def get_style_ontology_registry() -> StyleOntologyRegistry:
    """Return the cached style ontology registry."""
    return StyleOntologyRegistry()


def get_style_archetype(style: str | None) -> StyleArchetypeOntology | None:
    """Resolve a user style string to a formal archetype."""
    return get_style_ontology_registry().get_archetype(style)


def evaluate_archetype_alignment(
    *,
    style: str | None,
    colors: tuple[str, ...] = (),
    categories: tuple[str, ...] = (),
    materials: tuple[str, ...] = (),
    occasion: str | None = None,
) -> ArchetypeAlignmentResult | None:
    """Evaluate outfit metadata against formal archetype rules."""
    return get_style_ontology_registry().evaluate_alignment(
        style=style,
        colors=colors,
        categories=categories,
        materials=materials,
        occasion=occasion,
    )
