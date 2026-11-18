"""Structured schemas for deterministic wardrobe intelligence."""

from __future__ import annotations

try:
    from enum import StrEnum
except ImportError:
    from enum import Enum
    class StrEnum(str, Enum): pass

from pydantic import BaseModel, Field


class WardrobeGoalType(StrEnum):
    """Supported long-term wardrobe styling goals."""

    BUILD_CAPSULE_WARDROBE = "build_capsule_wardrobe"
    DRESS_MORE_PROFESSIONALLY = "dress_more_professionally"
    LOOK_TALLER = "look_taller"
    MINIMIZE_SHOPPING = "minimize_shopping"
    TRAVEL_LIGHT = "travel_light"


_GOAL_ALIASES: dict[str, WardrobeGoalType] = {
    "build_capsule_wardrobe": WardrobeGoalType.BUILD_CAPSULE_WARDROBE,
    "capsule": WardrobeGoalType.BUILD_CAPSULE_WARDROBE,
    "capsule wardrobe": WardrobeGoalType.BUILD_CAPSULE_WARDROBE,
    "dress_more_professionally": WardrobeGoalType.DRESS_MORE_PROFESSIONALLY,
    "professional": WardrobeGoalType.DRESS_MORE_PROFESSIONALLY,
    "dress more professionally": WardrobeGoalType.DRESS_MORE_PROFESSIONALLY,
    "look_taller": WardrobeGoalType.LOOK_TALLER,
    "look taller": WardrobeGoalType.LOOK_TALLER,
    "minimize_shopping": WardrobeGoalType.MINIMIZE_SHOPPING,
    "minimize shopping": WardrobeGoalType.MINIMIZE_SHOPPING,
    "travel_light": WardrobeGoalType.TRAVEL_LIGHT,
    "travel light": WardrobeGoalType.TRAVEL_LIGHT,
}


class CategoryDistribution(BaseModel):
    """Garment count for one engine bucket."""

    bucket: str
    label: str
    count: int = Field(ge=0)
    percentage: float = Field(ge=0.0, le=100.0)


class WardrobeInsight(BaseModel):
    """One deterministic wardrobe observation."""

    category: str
    title: str
    observation: str
    reasoning: str = ""


class WardrobeGap(BaseModel):
    """One missing or underrepresented wardrobe piece."""

    gap_id: str
    label: str
    bucket: str
    reason: str
    source: str = "fashion_knowledge"


class ShoppingPriority(BaseModel):
    """Prioritized wardrobe addition with deterministic explanation."""

    rank: int = Field(ge=1)
    label: str
    explanation: str
    impact_score: float = Field(ge=0.0, le=10.0)
    related_buckets: list[str] = Field(default_factory=list)


class WardrobeAnalysis(BaseModel):
    """Complete deterministic analysis of a user's wardrobe."""

    total_items: int = Field(ge=0)
    category_distribution: list[CategoryDistribution] = Field(default_factory=list)
    color_insights: list[WardrobeInsight] = Field(default_factory=list)
    season_insights: list[WardrobeInsight] = Field(default_factory=list)
    occasion_insights: list[WardrobeInsight] = Field(default_factory=list)
    balance_insights: list[WardrobeInsight] = Field(default_factory=list)
    gaps: list[WardrobeGap] = Field(default_factory=list)
    underused_opportunities: list[WardrobeInsight] = Field(default_factory=list)
    shopping_priorities: list[ShoppingPriority] = Field(default_factory=list)
    insights: list[WardrobeInsight] = Field(default_factory=list)
    versatile_garment_ids: list[str] = Field(default_factory=list)
    underused_garment_ids: list[str] = Field(default_factory=list)

    def has_signals(self) -> bool:
        """Return True when the analysis contains actionable wardrobe signals."""
        return bool(
            self.insights
            or self.gaps
            or self.shopping_priorities
            or self.underused_opportunities
        )


class GoalProfile(BaseModel):
    """Active long-term wardrobe goals for outfit evaluation."""

    active_goals: list[WardrobeGoalType] = Field(default_factory=list)
    primary_goal: WardrobeGoalType | None = None

    def has_active_goals(self) -> bool:
        """Return True when at least one wardrobe goal is active."""
        return bool(self.active_goals)

    @classmethod
    def from_sources(
        cls,
        *,
        stored_preferences: dict[str, object] | None = None,
        requested_goal: str | None = None,
    ) -> GoalProfile:
        """Parse goal profile from stored preferences and request hints."""
        goals: list[WardrobeGoalType] = []
        if stored_preferences:
            raw_goals = stored_preferences.get("wardrobe_goals") or stored_preferences.get(
                "active_wardrobe_goals"
            )
            if isinstance(raw_goals, list):
                for entry in raw_goals:
                    parsed = cls._parse_goal(str(entry))
                    if parsed is not None and parsed not in goals:
                        goals.append(parsed)
            single = stored_preferences.get("wardrobe_goal") or stored_preferences.get(
                "active_wardrobe_goal"
            )
            if single is not None:
                parsed = cls._parse_goal(str(single))
                if parsed is not None and parsed not in goals:
                    goals.append(parsed)

        if requested_goal:
            parsed = cls._parse_goal(requested_goal)
            if parsed is not None and parsed not in goals:
                goals.insert(0, parsed)

        primary = goals[0] if goals else None
        return cls(active_goals=goals, primary_goal=primary)

    @staticmethod
    def _parse_goal(value: str) -> WardrobeGoalType | None:
        normalized = value.strip().lower().replace("-", " ").replace("_", " ")
        if normalized in _GOAL_ALIASES:
            return _GOAL_ALIASES[normalized]
        compact = normalized.replace(" ", "_")
        if compact in _GOAL_ALIASES:
            return _GOAL_ALIASES[compact]
        for alias, goal in _GOAL_ALIASES.items():
            if alias in normalized or normalized in alias:
                return goal
        return None


def extract_goal_from_message(message: str) -> WardrobeGoalType | None:
    """Detect an active wardrobe goal mentioned in natural language."""
    lowered = message.strip().lower()
    phrases = (
        ("build a capsule wardrobe", WardrobeGoalType.BUILD_CAPSULE_WARDROBE),
        ("capsule wardrobe", WardrobeGoalType.BUILD_CAPSULE_WARDROBE),
        ("dress more professionally", WardrobeGoalType.DRESS_MORE_PROFESSIONALLY),
        ("look taller", WardrobeGoalType.LOOK_TALLER),
        ("minimize shopping", WardrobeGoalType.MINIMIZE_SHOPPING),
        ("travel light", WardrobeGoalType.TRAVEL_LIGHT),
    )
    for phrase, goal in phrases:
        if phrase in lowered:
            return goal
    return None
