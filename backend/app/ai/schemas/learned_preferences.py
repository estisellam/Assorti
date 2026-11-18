"""Future learned user preference signals for Adèle context building."""

from pydantic import BaseModel, Field


class LearnedUserPreferences(BaseModel):
    """Structured preference signals derived from user behavior over time."""

    liked_outfit_ids: list[str] = Field(default_factory=list)
    favorite_outfit_ids: list[str] = Field(default_factory=list)
    worn_outfit_ids: list[str] = Field(default_factory=list)
    saved_outfit_ids: list[str] = Field(default_factory=list)
    dismissed_recommendation_ids: list[str] = Field(default_factory=list)
    favorite_colors: list[str] = Field(default_factory=list)
    preferred_style_profile_ids: list[str] = Field(default_factory=list)

    def has_signals(self) -> bool:
        """Return True when at least one learned preference signal is present."""
        return any(
            [
                self.liked_outfit_ids,
                self.favorite_outfit_ids,
                self.worn_outfit_ids,
                self.saved_outfit_ids,
                self.dismissed_recommendation_ids,
                self.favorite_colors,
                self.preferred_style_profile_ids,
            ]
        )
