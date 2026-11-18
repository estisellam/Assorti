"""Intent-specific follow-up suggestion chips for Adèle conversations."""

from __future__ import annotations

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.structured_response import FollowUpSuggestion


def follow_up_suggestions_for_intent(
    intent: AdelleIntent,
    *,
    clarification_field: str | None = None,
) -> list[FollowUpSuggestion]:
    """Return context-aware follow-up chips for the active conversation intent."""
    if clarification_field == "occasion":
        return _outfit_builder_occasion_suggestions()
    if clarification_field == "style":
        return _style_suggestions()
    if clarification_field == "boldness":
        return _boldness_suggestions()
    if clarification_field == "season":
        return _season_suggestions()
    if clarification_field == "footwear":
        return _footwear_suggestions()
    if clarification_field == "shopping_goal":
        return _shopping_goal_suggestions()

    if intent == AdelleIntent.OUTFIT_RECOMMENDATION:
        return _outfit_builder_suggestions()
    if intent == AdelleIntent.STYLE_QUESTION:
        return _color_advice_suggestions()
    if intent == AdelleIntent.SHOPPING_RECOMMENDATION:
        return _shopping_suggestions()
    if intent == AdelleIntent.ITEM_EVALUATION:
        return _match_item_suggestions()
    if intent == AdelleIntent.WARDROBE_ANALYSIS:
        return _wardrobe_analysis_suggestions()
    return ()


def _outfit_builder_occasion_suggestions() -> list[FollowUpSuggestion]:
    return [
        FollowUpSuggestion(label="Wedding", message="Suggest an outfit for a wedding."),
        FollowUpSuggestion(label="Office", message="Suggest a polished outfit for the office."),
        FollowUpSuggestion(label="Dinner", message="Suggest an outfit for dinner."),
        FollowUpSuggestion(label="Party", message="Suggest an outfit for a party."),
        FollowUpSuggestion(label="Weekend", message="Suggest a relaxed weekend outfit."),
        FollowUpSuggestion(label="Vacation", message="Suggest a vacation outfit from my wardrobe."),
    ]


def _outfit_builder_suggestions() -> list[FollowUpSuggestion]:
    return [
        FollowUpSuggestion(label="Bolder", message="Make it bolder."),
        FollowUpSuggestion(label="More elegant", message="Make it more elegant."),
        FollowUpSuggestion(label="More casual", message="Make it more casual."),
        FollowUpSuggestion(label="More colorful", message="Make it more colorful."),
        FollowUpSuggestion(label="Swap shoes", message="Suggest different shoes with this look."),
        FollowUpSuggestion(label="Another look", message="Show me another outfit option."),
    ]


def _color_advice_suggestions() -> list[FollowUpSuggestion]:
    return [
        FollowUpSuggestion(label="Missing colors", message="Which colors am I missing in my wardrobe?"),
        FollowUpSuggestion(label="Best combinations", message="What color combinations work best from my wardrobe?"),
        FollowUpSuggestion(label="Skin tone palettes", message="Which colors in my wardrobe would suit my complexion best?"),
        FollowUpSuggestion(label="Seasonal palettes", message="Suggest seasonal color palettes based on my wardrobe."),
        FollowUpSuggestion(label="Statement colors", message="Which accent colors would add the most new combinations?"),
        FollowUpSuggestion(label="Neutral wardrobe", message="How neutral is my wardrobe, and should I add more color?"),
        FollowUpSuggestion(label="Accent colors", message="What accent colors should I introduce next?"),
        FollowUpSuggestion(label="Color clashes", message="Are there any color clashes or redundancies in my wardrobe?"),
    ]


def _shopping_suggestions() -> list[FollowUpSuggestion]:
    return [
        FollowUpSuggestion(label="Should I buy this?", message="Should I buy this piece for my wardrobe?"),
        FollowUpSuggestion(label="Wardrobe gaps", message="What wardrobe gaps should I prioritize when shopping?"),
        FollowUpSuggestion(label="Compare items", message="Help me compare potential purchases for my wardrobe."),
        FollowUpSuggestion(label="Capsule wardrobe", message="What essentials should I buy for a capsule wardrobe?"),
        FollowUpSuggestion(label="Worth investing in", message="Which pieces would be worth investing in next?"),
    ]


def _match_item_suggestions() -> list[FollowUpSuggestion]:
    return [
        FollowUpSuggestion(label="Match these shoes", message="What outfits work with these shoes in my wardrobe?"),
        FollowUpSuggestion(label="Build around this dress", message="Build an outfit around this dress."),
        FollowUpSuggestion(label="Style this jacket", message="How should I style this jacket with my wardrobe?"),
        FollowUpSuggestion(label="What trousers fit?", message="What trousers would pair well with this piece?"),
    ]


def _wardrobe_analysis_suggestions() -> list[FollowUpSuggestion]:
    return [
        FollowUpSuggestion(label="Wardrobe strengths", message="What are the strengths of my wardrobe?"),
        FollowUpSuggestion(label="Weaknesses", message="What weaknesses or gaps should I address?"),
        FollowUpSuggestion(label="Capsule score", message="How capsule-ready is my wardrobe?"),
        FollowUpSuggestion(label="Most versatile items", message="Which items in my wardrobe are the most versatile?"),
        FollowUpSuggestion(label="Least used garments", message="Which garments am I underusing?"),
    ]


def _style_suggestions() -> list[FollowUpSuggestion]:
    return [
        FollowUpSuggestion(label="Classic", message="Keep it classic."),
        FollowUpSuggestion(label="Minimal", message="Keep it minimal."),
        FollowUpSuggestion(label="Quiet Luxury", message="A quiet luxury direction, please."),
        FollowUpSuggestion(label="Old Money", message="An old money aesthetic, please."),
        FollowUpSuggestion(label="Colorful", message="Make it more colorful."),
    ]


def _boldness_suggestions() -> list[FollowUpSuggestion]:
    return [
        FollowUpSuggestion(label="Understated", message="Keep it understated."),
        FollowUpSuggestion(label="Refined", message="Refined but not loud."),
        FollowUpSuggestion(label="Bold", message="Make it bold."),
        FollowUpSuggestion(label="Very Bold", message="Make it very bold."),
        FollowUpSuggestion(label="Statement Look", message="Give me a statement look."),
    ]


def _season_suggestions() -> list[FollowUpSuggestion]:
    return [
        FollowUpSuggestion(label="Spring", message="For spring."),
        FollowUpSuggestion(label="Summer", message="For summer."),
        FollowUpSuggestion(label="Autumn", message="For autumn."),
        FollowUpSuggestion(label="Winter", message="For winter."),
    ]


def _footwear_suggestions() -> list[FollowUpSuggestion]:
    return [
        FollowUpSuggestion(label="Heels", message="With heels, please."),
        FollowUpSuggestion(label="Flats", message="With flats, please."),
    ]


def _shopping_goal_suggestions() -> list[FollowUpSuggestion]:
    return [
        FollowUpSuggestion(label="Wardrobe gaps", message="Help me identify wardrobe gaps to shop for."),
        FollowUpSuggestion(label="Statement piece", message="I'm looking for a statement piece."),
        FollowUpSuggestion(label="Work essentials", message="I need work wardrobe essentials."),
        FollowUpSuggestion(label="Footwear", message="I'm shopping for shoes."),
        FollowUpSuggestion(label="Outerwear", message="I need a jacket or coat."),
    ]
