"""Registry for fashion evaluator modules."""

from __future__ import annotations

from functools import lru_cache

from app.ai.fashion_intelligence.base import FashionEvaluator
from app.ai.fashion_intelligence.evaluators import DEFAULT_EVALUATORS


class FashionEvaluatorRegistry:
    """Loads and exposes independent fashion evaluator modules."""

    def __init__(self, evaluators: tuple[FashionEvaluator, ...] | None = None) -> None:
        if evaluators is None:
            self._evaluators = tuple(evaluator_class() for evaluator_class in DEFAULT_EVALUATORS)
        else:
            self._evaluators = evaluators

    def list_evaluators(self) -> tuple[FashionEvaluator, ...]:
        return self._evaluators

    def register_evaluator(self, evaluator: FashionEvaluator) -> None:
        """Register an additional evaluator without modifying existing modules."""
        self._evaluators = (*self._evaluators, evaluator)


@lru_cache(maxsize=1)
def get_fashion_evaluator_registry() -> FashionEvaluatorRegistry:
    """Return the cached default evaluator registry."""
    return FashionEvaluatorRegistry()
