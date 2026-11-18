"""Base contracts for fashion knowledge and future body-aware styling."""

from __future__ import annotations

from typing import Any, Protocol

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext


class FashionKnowledgeModule(Protocol):
    """Legacy protocol for code-based knowledge modules."""

    module_id: str
    name: str

    def relevant_principles(self, context: KnowledgeEvaluationContext) -> list[AppliedFashionPrinciple]:
        """Return principles relevant to the current evaluation context."""

    def guidance(self, context: KnowledgeEvaluationContext) -> str:
        """Return stylist guidance text for LLM reasoning."""


class BodyProportionProfile(Protocol):
    """Future body proportion profile returned by body-aware analysis."""

    profile_id: str
    label: str
    styling_notes: tuple[str, ...]


class BodyProportionAnalyzer(Protocol):
    """Future interface for body-aware styling support.

    Not implemented in this phase. Reserved for Kibbe, visual balance,
    and proportion-aware recommendations.
    """

    enabled: bool

    def analyze(self, image_data: bytes | None = None, **kwargs: Any) -> BodyProportionProfile | None:
        """Analyze body proportions when image data is available."""
