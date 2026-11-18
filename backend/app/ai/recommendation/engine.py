"""Future deterministic outfit recommendation engine contracts."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.ai.intelligence.schemas import StylistBrief
from app.ai.schemas.wardrobe_context import WardrobeContext
from app.ai.wardrobe_index.schemas import WardrobeIndex
from app.ai.style_knowledge.schemas import StyleKnowledgeSnapshot


@dataclass(frozen=True)
class OutfitCandidate:
    """Deterministic outfit candidate generated before LLM explanation."""

    item_ids: tuple[UUID, ...]
    score: float  # Normalized rank score in [0, 1]
    rationale_tags: tuple[str, ...]


class OutfitCandidateEngine(Protocol):
    """Protocol for rule-based outfit candidate generation."""

    def generate_candidates(
        self,
        *,
        wardrobe_context: WardrobeContext,
        occasion: str | None,
        season: str | None,
        style: str | None,
        stylist_brief: StylistBrief | None = None,
        footwear_preference: str | None = None,
        color_constraints: tuple[str, ...] = (),
        wardrobe_index: WardrobeIndex | None = None,
        limit: int = 5,
    ) -> list[OutfitCandidate]:
        """Generate ranked outfit candidates for the authenticated user."""

    def generate_best(
        self,
        *,
        wardrobe_context: WardrobeContext,
        occasion: str | None,
        season: str | None,
        style: str | None,
        stylist_brief: StylistBrief | None = None,
        footwear_preference: str | None = None,
        color_constraints: tuple[str, ...] = (),
        wardrobe_index: WardrobeIndex | None = None,
    ) -> OutfitCandidate | None:
        """Return the top-ranked outfit candidate."""

