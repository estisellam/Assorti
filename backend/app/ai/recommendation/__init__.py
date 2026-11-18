"""Recommendation engine exports."""

__all__ = ["OutfitCandidate", "OutfitCandidateEngine", "RenderableOutfitResolver"]


def __getattr__(name: str):
    if name in {"OutfitCandidate", "OutfitCandidateEngine"}:
        from app.ai.recommendation.engine import OutfitCandidate, OutfitCandidateEngine

        return {
            "OutfitCandidate": OutfitCandidate,
            "OutfitCandidateEngine": OutfitCandidateEngine,
        }[name]
    if name == "RenderableOutfitResolver":
        from app.ai.recommendation.renderable_outfit_resolver import (
            RenderableOutfitResolver,
        )

        return RenderableOutfitResolver
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
