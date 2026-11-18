"""Learned preference provider contracts."""

from typing import Protocol
from uuid import UUID

from app.ai.preference_learning.schemas import UserPreferenceProfile
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, LearnedPreferencesContext


class LearnedPreferencesProvider(Protocol):
    """Loads learned user behavior signals for context assembly."""

    def get_for_user(self, user_id: UUID) -> LearnedPreferencesContext:
        """Return learned preferences for the authenticated user."""

    def get_profile_for_user(
        self,
        user_id: UUID,
        *,
        conversation_history: list[ConversationHistoryEntry] | None = None,
    ) -> UserPreferenceProfile | None:
        """Return the structured preference profile for the authenticated user."""


class PlaceholderLearnedPreferencesProvider:
    """Returns empty learned preferences until persistence exists."""

    def get_for_user(self, user_id: UUID) -> LearnedPreferencesContext:
        """Return placeholder learned preferences scoped to the user."""
        _ = user_id
        return LearnedPreferencesContext(is_placeholder=True, source="placeholder")

    def get_profile_for_user(
        self,
        user_id: UUID,
        *,
        conversation_history: list[ConversationHistoryEntry] | None = None,
    ) -> UserPreferenceProfile | None:
        """Return no structured profile for placeholder mode."""
        _ = user_id
        _ = conversation_history
        return None
