"""Premium quick action and suggested prompt definitions for Adèle."""

from dataclasses import dataclass

from modules.stylist.dto import QuickActionSpec


@dataclass(frozen=True)
class SuggestedPrompt:
    """Single-line welcome prompt shown before the first message."""

    action_id: str
    icon_name: str
    label: str


QUICK_ACTIONS: tuple[QuickActionSpec, ...] = (
    QuickActionSpec(
        action_id="build_outfit",
        icon_name="gem",
        title="Build an Outfit",
        subtitle="Curated from your wardrobe",
        explicit_intent="outfit_recommendation",
        message="Help me build a complete outfit from my wardrobe today.",
    ),
    QuickActionSpec(
        action_id="style_me",
        icon_name="dress",
        title="Style Me",
        subtitle="Personal styling guidance",
        explicit_intent="outfit_recommendation",
        message="Style me with something that feels elevated and current.",
    ),
    QuickActionSpec(
        action_id="shopping",
        icon_name="bag",
        title="Shopping Advice",
        subtitle="Smart gaps and purchases",
        explicit_intent="shopping_recommendation",
        message="What should I buy next to improve my wardrobe balance?",
    ),
    QuickActionSpec(
        action_id="match_item",
        icon_name="shirt",
        title="Match This Item",
        subtitle="Compatibility styling",
        explicit_intent="item_evaluation",
        message="Help me evaluate how a new clothing item would fit my wardrobe.",
    ),
    QuickActionSpec(
        action_id="color_advice",
        icon_name="image",
        title="Color Advice",
        subtitle="Palette and harmony guidance",
        explicit_intent="style_question",
        message="Help me understand which colors work best with my wardrobe.",
    ),
    QuickActionSpec(
        action_id="analyze",
        icon_name="sliders",
        title="Wardrobe Analysis",
        subtitle="Editorial wardrobe insights",
        explicit_intent="wardrobe_analysis",
        message="Analyze my wardrobe and highlight gaps or imbalances.",
    ),
    QuickActionSpec(
        action_id="today",
        icon_name="coat",
        title="Dress for Today",
        subtitle="Weather-ready styling",
        explicit_intent="outfit_recommendation",
        message="Suggest an outfit I can wear today from my wardrobe.",
    ),
    QuickActionSpec(
        action_id="work",
        icon_name="briefcase",
        title="Office Outfit",
        subtitle="Polished professional look",
        explicit_intent="outfit_recommendation",
        message="Suggest a refined outfit for work using my wardrobe.",
        requested_occasion="work",
    ),
    QuickActionSpec(
        action_id="capsule_wardrobe",
        icon_name="sun",
        title="Capsule Wardrobe",
        subtitle="Curated essentials plan",
        explicit_intent="wardrobe_analysis",
        message="Help me build a refined capsule wardrobe from what I already own.",
    ),
)

SUGGESTED_PROMPTS: tuple[SuggestedPrompt, ...] = (
    SuggestedPrompt("build_outfit", "gem", "Build me an outfit"),
    SuggestedPrompt("shopping", "bag", "Help me style a new purchase"),
    SuggestedPrompt("match_item", "shirt", "Match an item"),
    SuggestedPrompt("color_advice", "image", "Analyze my wardrobe colors"),
    SuggestedPrompt("analyze", "sliders", "Discover wardrobe gaps"),
    SuggestedPrompt("work", "briefcase", "Office outfit ideas"),
    SuggestedPrompt("capsule_wardrobe", "sun", "Vacation capsule"),
)

QUICK_ACTIONS_BY_ID: dict[str, QuickActionSpec] = {
    action.action_id: action for action in QUICK_ACTIONS
}
