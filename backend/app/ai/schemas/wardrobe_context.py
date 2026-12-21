"""Typed wardrobe context schemas for Adèle prompt assembly."""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from pydantic import BaseModel, Field

from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.item_evaluation import ItemEvaluationMetadata
from app.ai.schemas.learned_preferences import LearnedUserPreferences
from app.ai.style_knowledge.schemas import (
    ColorHarmonyGroup,
    DressCodeRule,
    OutfitCompositionRule,
    SeasonalRule,
    StyleProfile,
)

if TYPE_CHECKING:
    from app.ai.preference_learning.schemas import UserPreferenceProfile
    from app.ai.wardrobe_intelligence.schemas import GoalProfile, WardrobeAnalysis


class ContextRequestOptions(BaseModel):
    """Configurable limits for wardrobe context assembly."""

    max_relevant_items: int = Field(default=24, ge=1, le=100)
    max_recent_items: int = Field(default=8, ge=1, le=50)
    max_favorite_items: int = Field(default=12, ge=1, le=50)
    max_outfits: int = Field(default=12, ge=1, le=50)
    max_conversation_messages: int = Field(default=20, ge=1, le=100)
    include_style_knowledge: bool = False


class WardrobeContextRequest(BaseModel):
    """Input payload for building a scoped wardrobe context."""

    authenticated_user_id: UUID
    intent: AdelleIntent
    requested_style: str | None = None
    requested_occasion: str | None = None
    requested_season: str | None = None
    creativity_level: int | None = None
    item_evaluation_metadata: ItemEvaluationMetadata | None = None
    conversation_id: UUID | None = None
    user_message: str | None = None
    locale: str | None = None
    options: ContextRequestOptions = Field(default_factory=ContextRequestOptions)


class CalendarEventContext(BaseModel):
    """Scheduled calendar event used as outfit consultation context."""

    event_id: UUID
    event_title: str
    occasion: str
    dress_code: str | None = None
    event_date: date
    location: str | None = None
    starts_at: datetime | None = None
    all_day: bool = False
    occasion_type: str = "Casual"

    def prompt_line(self) -> str:
        """Single-line event summary for styling prompts."""
        from app.ai.recommendation.calendar_styling import format_event_time_label

        time_label = format_event_time_label(self.starts_at, all_day=self.all_day)
        return f"{self.event_title} (Occasion Type: {self.occasion_type}, Time: {time_label})"

    def editorial_note(self) -> str:
        """Instruction so Adèle styles for the event without asking for occasion."""
        when = self.event_date.isoformat()
        dress = f" Dress code: {self.dress_code}." if self.dress_code else ""
        place = f" Location: {self.location}." if self.location else ""
        return (
            f"The user is dressing for calendar event '{self.event_title}' on {when} "
            f"(occasion: {self.occasion}, occasion type: {self.occasion_type}).{dress}{place} "
            "Prioritize the dress code and occasion required by this scheduled event. "
            "Do not ask what they are dressing for."
        )


class StylePreferenceScore(BaseModel):
    """Ranked style preference signal."""

    style_id: str
    score: float = Field(ge=0.0, le=1.0)
    source: str


class UserPreferencesContext(BaseModel):
    """Fashion-related user preference context."""

    requested_style: str | None = None
    requested_occasion: str | None = None
    requested_season: str | None = None
    favorite_styles: list[str] = Field(default_factory=list)
    favorite_colors: list[str] = Field(default_factory=list)
    avoided_styles: list[str] = Field(default_factory=list)
    avoided_colors: list[str] = Field(default_factory=list)
    style_rankings: list[StylePreferenceScore] = Field(default_factory=list)


class WardrobeSummary(BaseModel):
    """High-level wardrobe statistics."""

    total_items: int = 0
    total_outfits: int = 0
    favorite_items_count: int = 0


class CategoryCount(BaseModel):
    """Category distribution entry."""

    category: str
    count: int


class ColorCount(BaseModel):
    """Color distribution entry."""

    color: str
    count: int


class SeasonCount(BaseModel):
    """Season distribution entry."""

    season: str
    count: int


class WardrobeItemContext(BaseModel):
    """Sanitized clothing item for LLM context."""

    id: UUID
    name: str
    category: str
    color: str | None = None
    season: str | None = None
    occasion: str | None = None
    brand: str | None = None
    is_favorite: bool = False
    tags: list[str] = Field(default_factory=list)
    fashion_metadata: GarmentFashionMetadata | None = None
    image_path: str | None = None
    image_crop: dict | None = None


class OutfitContext(BaseModel):
    """Sanitized outfit for LLM context."""

    id: UUID
    name: str
    season: str | None = None
    occasion: str | None = None
    is_favorite: bool = False
    item_ids: list[UUID] = Field(default_factory=list)


class ConversationHistoryEntry(BaseModel):
    """Sanitized conversation message."""

    role: str
    content: str
    created_at: datetime | None = None
    outfit_generated: bool = False
    generated_outfit_item_ids: list[UUID] = Field(default_factory=list)
    identity_topic: str | None = None
    clarification_field: str | None = None


class LearnedPreferencesContext(LearnedUserPreferences):
    """Learned behavior signals with placeholder metadata."""

    liked_outfit_styles: list[str] = Field(default_factory=list)
    disliked_outfit_styles: list[str] = Field(default_factory=list)
    dismissed_colors: list[str] = Field(default_factory=list)
    frequently_saved_categories: list[str] = Field(default_factory=list)
    repeatedly_selected_garment_ids: list[str] = Field(default_factory=list)
    favorite_outfit_combinations: list[list[str]] = Field(default_factory=list)
    is_placeholder: bool = True
    source: str = "placeholder"


class StyleKnowledgeContext(BaseModel):
    """Relevant subset of internal fashion knowledge."""

    style_profiles: list[StyleProfile] = Field(default_factory=list)
    color_harmonies: list[ColorHarmonyGroup] = Field(default_factory=list)
    outfit_rules: list[OutfitCompositionRule] = Field(default_factory=list)
    dress_codes: list[DressCodeRule] = Field(default_factory=list)
    seasonal_rules: list[SeasonalRule] = Field(default_factory=list)


class WardrobeContext(BaseModel):
    """Structured, user-scoped context for Adèle."""

    intent: AdelleIntent
    user_preferences: UserPreferencesContext
    wardrobe_summary: WardrobeSummary
    category_breakdown: list[CategoryCount] = Field(default_factory=list)
    color_distribution: list[ColorCount] = Field(default_factory=list)
    season_distribution: list[SeasonCount] = Field(default_factory=list)
    underrepresented_categories: list[str] = Field(default_factory=list)
    wardrobe_items: list[WardrobeItemContext] = Field(default_factory=list)
    favorite_items: list[WardrobeItemContext] = Field(default_factory=list)
    recently_added: list[WardrobeItemContext] = Field(default_factory=list)
    saved_outfits: list[OutfitContext] = Field(default_factory=list)
    favorite_outfits: list[OutfitContext] = Field(default_factory=list)
    learned_preferences: LearnedPreferencesContext = Field(
        default_factory=LearnedPreferencesContext
    )
    user_preference_profile: UserPreferenceProfile | None = None
    wardrobe_analysis: WardrobeAnalysis | None = None
    goal_profile: GoalProfile | None = None
    style_knowledge: StyleKnowledgeContext | None = None
    conversation_history: list[ConversationHistoryEntry] = Field(default_factory=list)
    # Looks from the past week in other conversations; used only for diversity scoring.
    recent_looks: list[ConversationHistoryEntry] = Field(default_factory=list, exclude=True)
    item_evaluation_metadata: ItemEvaluationMetadata | None = None
    calendar_event: CalendarEventContext | None = None
    scheduled_events: list[CalendarEventContext] = Field(default_factory=list)
    styling_target_date: date | None = None
    wardrobe_audit: dict[str, object] | None = None

    def scheduled_events_prompt(self) -> str:
        """Format all scheduled events for the target styling date."""
        from app.ai.recommendation.calendar_styling import format_scheduled_events_prompt

        if not self.scheduled_events:
            return ""
        target = self.styling_target_date or self.scheduled_events[0].event_date
        return format_scheduled_events_prompt(self.scheduled_events, target)

    def to_llm_payload(self) -> dict[str, object]:
        """Return an allowlisted, sanitized payload suitable for LLM assembly."""
        from app.ai.security.context_sanitizer import sanitize_wardrobe_context

        return sanitize_wardrobe_context(self)


def _rebuild_forward_refs() -> None:
    from app.ai.preference_learning.schemas import UserPreferenceProfile
    from app.ai.wardrobe_intelligence.schemas import GoalProfile, WardrobeAnalysis

    WardrobeContext.model_rebuild(
        _types_namespace={
            "UserPreferenceProfile": UserPreferenceProfile,
            "GoalProfile": GoalProfile,
            "WardrobeAnalysis": WardrobeAnalysis,
        }
    )


_rebuild_forward_refs()


def diversity_history(context: "WardrobeContext") -> list[ConversationHistoryEntry]:
    """Past-week looks followed by this conversation's history, oldest first."""
    seen = {
        frozenset(entry.generated_outfit_item_ids)
        for entry in context.conversation_history
        if entry.generated_outfit_item_ids
    }
    earlier = [
        entry
        for entry in context.recent_looks
        if frozenset(entry.generated_outfit_item_ids) not in seen
    ]
    return [*earlier, *context.conversation_history]
