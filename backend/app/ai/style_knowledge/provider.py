"""Loader for Assorti's internal fashion knowledge base."""

import json
from functools import lru_cache
from pathlib import Path

from app.ai.style_knowledge.schemas import (
    ColorHarmonyGroup,
    CompatibilityRule,
    DressCodeRule,
    OutfitCompositionRule,
    SeasonalRule,
    StyleKnowledgeSnapshot,
    StyleProfile,
)

STYLE_KNOWLEDGE_DIR = Path(__file__).resolve().parent


class StyleKnowledgeProvider:
    """Loads and exposes application-owned fashion intelligence."""

    def __init__(self, knowledge_dir: Path | None = None) -> None:
        self._knowledge_dir = knowledge_dir or STYLE_KNOWLEDGE_DIR

    def get_style_profiles(self) -> list[StyleProfile]:
        """Return all configured style profiles."""
        payload = self._read_json("style_profiles.json")
        return [StyleProfile.model_validate(item) for item in payload["profiles"]]

    def get_style_profile(self, profile_id: str) -> StyleProfile | None:
        """Return a style profile by identifier."""
        normalized = profile_id.strip().lower().replace(" ", "_")
        return next(
            (profile for profile in self.get_style_profiles() if profile.id == normalized),
            None,
        )

    def get_color_harmonies(self) -> list[ColorHarmonyGroup]:
        """Return authoritative color harmony groups."""
        payload = self._read_json("color_harmony.json")
        return [
            ColorHarmonyGroup.model_validate(item) for item in payload["harmonies"]
        ]

    def get_outfit_composition_rules(self) -> list[OutfitCompositionRule]:
        """Return outfit composition rules."""
        payload = self._read_json("outfit_rules.json")
        return [
            OutfitCompositionRule.model_validate(item)
            for item in payload["composition_rules"]
        ]

    def get_compatibility_rules(self) -> list[CompatibilityRule]:
        """Return compatibility rules for outfit generation."""
        payload = self._read_json("outfit_rules.json")
        return [
            CompatibilityRule.model_validate(item)
            for item in payload["compatibility_rules"]
        ]

    def get_dress_codes(self) -> list[DressCodeRule]:
        """Return dress code definitions."""
        payload = self._read_json("dress_codes.json")
        return [DressCodeRule.model_validate(item) for item in payload["dress_codes"]]

    def get_seasonal_rules(self) -> list[SeasonalRule]:
        """Return seasonal styling rules."""
        payload = self._read_json("seasonal_rules.json")
        return [SeasonalRule.model_validate(item) for item in payload["seasons"]]

    def build_snapshot(self) -> StyleKnowledgeSnapshot:
        """Return a summarized knowledge snapshot for future context building."""
        return StyleKnowledgeSnapshot(
            style_profiles=self.get_style_profiles(),
            color_harmonies=self.get_color_harmonies(),
            outfit_rules=self.get_outfit_composition_rules(),
            compatibility_rules=self.get_compatibility_rules(),
            dress_codes=self.get_dress_codes(),
            seasonal_rules=self.get_seasonal_rules(),
        )

    def _read_json(self, filename: str) -> dict[str, object]:
        path = self._knowledge_dir / filename
        with path.open(encoding="utf-8") as handle:
            payload = json.load(handle)
        if not isinstance(payload, dict):
            raise ValueError(f"Knowledge file {filename} must contain a JSON object.")
        return payload


@lru_cache(maxsize=1)
def get_style_knowledge_provider() -> StyleKnowledgeProvider:
    """Return a cached style knowledge provider."""
    return StyleKnowledgeProvider()
