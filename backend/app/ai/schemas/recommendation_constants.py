"""Known values for rich Adèle recommendation validation."""

from enum import Enum


class RecommendationPriority(str, Enum):
    """Priority level for recommendations and wardrobe gaps."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class EstimatedImpact(str, Enum):
    """Estimated wardrobe impact of a shopping suggestion."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class WardrobeBalance(str, Enum):
    """High-level wardrobe balance assessment."""

    BALANCED = "balanced"
    SKEWED = "skewed"
    SPARSE = "sparse"


class WardrobeGapType(str, Enum):
    """Structured wardrobe gap categories."""

    MISSING_CATEGORY = "missing_category"
    COLOR_IMBALANCE = "color_imbalance"
    MISSING_SEASONAL = "missing_seasonal"
    DUPLICATE_CATEGORY = "duplicate_category"
    MISSING_FORMAL_WEAR = "missing_formal_wear"
    MISSING_CASUAL_WEAR = "missing_casual_wear"
    WARDROBE_BALANCE = "wardrobe_balance"


KNOWN_MATCH_FACTORS: frozenset[str] = frozenset(
    {
        "requested_style",
        "favorite_color",
        "favorite_colors",
        "season_match",
        "occasion_match",
        "color_harmony",
        "favorite_item",
        "style_profile",
        "learned_preferences",
        "wardrobe_statistics",
    }
)

KNOWN_RECOMMENDATION_SOURCES: frozenset[str] = frozenset(
    {
        "requested_style",
        "learned_preferences",
        "color_harmony",
        "wardrobe_statistics",
        "favorite_items",
        "outfit_rules",
        "outfit_engine",
        "style_profile",
        "llm_reasoning",
        "favorite_colors",
    }
)

RECOMMENDATION_VERSION = "1.1"
PROMPT_VERSION = "1.1"
CONTEXT_VERSION = "1.0"
