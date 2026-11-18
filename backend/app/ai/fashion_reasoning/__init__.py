"""Adèle fashion reasoning agent."""

from app.ai.fashion_reasoning.schemas import FashionReasoningRequest, FashionReasoningResult

__all__ = (
    "AdeleFashionReasoningAgent",
    "FashionReasoningRequest",
    "FashionReasoningResult",
)


def __getattr__(name: str):
    if name == "AdeleFashionReasoningAgent":
        from app.ai.fashion_reasoning.agent import AdeleFashionReasoningAgent

        return AdeleFashionReasoningAgent
    raise AttributeError(name)
