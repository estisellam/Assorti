"""Hybrid fashion intelligence engine for outfit candidate evaluation."""

from app.ai.fashion_intelligence.schemas import FashionEvaluationReport, ModuleEvaluationResult

__all__ = (
    "OutfitFashionIntelligenceEngine",
    "OutfitExplanation",
    "OutfitExplanationBuilder",
    "OutfitQualityRanker",
    "FashionEvaluationReport",
    "ModuleEvaluationResult",
)


def __getattr__(name: str):
    if name == "OutfitFashionIntelligenceEngine":
        from app.ai.fashion_intelligence.engine import OutfitFashionIntelligenceEngine

        return OutfitFashionIntelligenceEngine
    if name == "OutfitExplanationBuilder":
        from app.ai.fashion_intelligence.explanation_builder import OutfitExplanationBuilder

        return OutfitExplanationBuilder
    if name == "OutfitExplanation":
        from app.ai.fashion_intelligence.explanation_schemas import OutfitExplanation

        return OutfitExplanation
    if name == "OutfitQualityRanker":
        from app.ai.fashion_intelligence.ranking import OutfitQualityRanker

        return OutfitQualityRanker
    raise AttributeError(name)
