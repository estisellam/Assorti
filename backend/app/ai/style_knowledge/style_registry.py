"""Centralized style taxonomy and alias resolution."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.ai.style_knowledge.provider import StyleKnowledgeProvider
from app.ai.style_knowledge.schemas import StyleProfile

# Aliases for styles not yet defined as full profiles map to the closest profile id.
_STYLE_ALIAS_OVERRIDES: dict[str, str] = {
    "timeless": "classic",
    "minimalist": "minimal",
    "scandinavian": "scandinavian",
    "casual_chic": "smart_casual",
    "office_chic": "business",
    "business_casual": "smart_casual",
    "business_formal": "business",
    "preppy": "classic",
    "feminine": "romantic",
    "cottagecore": "boho",
    "coastal": "casual",
    "resort": "casual",
    "athleisure": "sporty",
    "y2k": "streetwear",
    "vintage": "classic",
    "dark_academia": "dark_academia",
    "light_academia": "classic",
    "edgy": "streetwear",
    "rock": "streetwear",
    "grunge": "streetwear",
    "monochrome": "minimal",
    "color_blocking": "bold",
    "elegant_evening": "evening",
    "wedding_guest": "evening",
    "luxury_casual": "quiet_luxury",
    "stealth_wealth": "quiet_luxury",
    "french_chic": "parisian_chic",
    "parisian": "parisian_chic",
    "modern_minimal": "minimal",
    "clean": "minimal",
}


@dataclass(frozen=True)
class ResolvedStyleProfile:
    """Style direction extracted from natural language."""

    primary_style: str
    secondary_style: str | None = None
    profile: StyleProfile | None = None
    formality_hint: str | None = None
    color_direction: tuple[str, ...] = ()
    exclusions: tuple[str, ...] = ()


@lru_cache(maxsize=1)
def _provider() -> StyleKnowledgeProvider:
    return StyleKnowledgeProvider()


def normalize_style_id(value: str) -> str:
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def resolve_style_id(raw_style: str) -> str | None:
    """Resolve a style phrase to a canonical profile id."""
    normalized = normalize_style_id(raw_style)
    if not normalized:
        return None
    provider = _provider()
    if provider.get_style_profile(normalized) is not None:
        return normalized
    if normalized in _STYLE_ALIAS_OVERRIDES:
        return _STYLE_ALIAS_OVERRIDES[normalized]
    for profile in provider.get_style_profiles():
        aliases = {normalize_style_id(alias) for alias in profile.aliases}
        aliases.add(normalize_style_id(profile.name))
        aliases.add(profile.id)
        if normalized in aliases:
            return profile.id
    return _STYLE_ALIAS_OVERRIDES.get(normalized)


def get_style_profile(style_id: str | None) -> StyleProfile | None:
    if style_id is None:
        return None
    resolved = resolve_style_id(style_id)
    if resolved is None:
        return None
    return _provider().get_style_profile(resolved)


def list_supported_style_ids() -> tuple[str, ...]:
    provider = _provider()
    ids = {profile.id for profile in provider.get_style_profiles()}
    ids.update(_STYLE_ALIAS_OVERRIDES.values())
    ids.update(_STYLE_ALIAS_OVERRIDES.keys())
    return tuple(sorted(ids))


__all__ = [
    "ResolvedStyleProfile",
    "get_style_profile",
    "list_supported_style_ids",
    "normalize_style_id",
    "resolve_style_id",
]
