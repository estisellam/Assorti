"""Deterministic preference learning for outfit personalization."""

from app.ai.preference_learning.schemas import PreferenceSignal, UserPreferenceProfile

__all__ = (
    "PreferenceLearningService",
    "PreferenceSignal",
    "UserPreferenceProfile",
)


def __getattr__(name: str):
    if name == "PreferenceLearningService":
        from app.ai.preference_learning.service import PreferenceLearningService

        return PreferenceLearningService
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
