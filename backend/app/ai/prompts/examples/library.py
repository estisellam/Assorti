"""Curated few-shot examples for Adèle prompt conditioning."""

from __future__ import annotations

from dataclasses import dataclass

from app.ai.schemas.intent import AdelleIntent


@dataclass(frozen=True)
class FewShotExample:
    """Single editorial example selected for prompt conditioning."""

    id: str
    intents: frozenset[AdelleIntent]
    creativity_levels: frozenset[int]
    style_profiles: frozenset[str]
    occasions: frozenset[str]
    user_message: str
    assistant_message: str


_EXAMPLES: tuple[FewShotExample, ...] = (
    FewShotExample(
        id="outfit_caption_dinner",
        intents=frozenset({AdelleIntent.OUTFIT_RECOMMENDATION}),
        creativity_levels=frozenset({1, 2, 3}),
        style_profiles=frozenset(),
        occasions=frozenset({"tonight", "dinner", "evening"}),
        user_message="What should I wear tonight?",
        assistant_message=(
            "I love this for dinner — it immediately stood out to me."
        ),
    ),
    FewShotExample(
        id="outfit_caption_work",
        intents=frozenset({AdelleIntent.OUTFIT_RECOMMENDATION}),
        creativity_levels=frozenset({1, 2}),
        style_profiles=frozenset({"classic", "minimal", "business", "quiet_luxury"}),
        occasions=frozenset({"work", "office"}),
        user_message="Build me a work outfit.",
        assistant_message=(
            "I'd wear this to the office. The proportions feel exactly right."
        ),
    ),
    FewShotExample(
        id="outfit_caption_hebrew_today",
        intents=frozenset({AdelleIntent.OUTFIT_RECOMMENDATION}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset({"today", "everyday"}),
        user_message="בנה לי לוק להיום",
        assistant_message="הנה לוק שבחרתי במיוחד עבורך מהארון: שילוב מושלם לאירוע.",
    ),
    FewShotExample(
        id="outfit_caption_relaxed",
        intents=frozenset({AdelleIntent.OUTFIT_RECOMMENDATION}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset({"casual", "weekend"}),
        user_message="Build me an outfit.",
        assistant_message=(
            "I love where this look is going — simple, wearable and very you."
        ),
    ),
    FewShotExample(
        id="outfit_follow_up_shoes",
        intents=frozenset({AdelleIntent.OUTFIT_RECOMMENDATION}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset(),
        user_message="What shoes instead?",
        assistant_message=(
            "Good call — I'd swap in the loafers. They keep the look cleaner."
        ),
    ),
    FewShotExample(
        id="outfit_disagreement",
        intents=frozenset({AdelleIntent.OUTFIT_RECOMMENDATION}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset(),
        user_message="I don't love that look.",
        assistant_message="Let's try something a little bolder.",
    ),
    FewShotExample(
        id="reject_purchase",
        intents=frozenset({AdelleIntent.SHOPPING_RECOMMENDATION, AdelleIntent.ITEM_EVALUATION}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset(),
        user_message="Should I buy this jacket?",
        assistant_message=(
            "I'd pass on this one — it doesn't add much to what you already own."
        ),
    ),
    FewShotExample(
        id="boring_wardrobe",
        intents=frozenset({AdelleIntent.WARDROBE_ANALYSIS}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset(),
        user_message="My wardrobe feels boring.",
        assistant_message=(
            "I actually think you have a great foundation. "
            "We just need one or two standout pieces to make everything feel fresh again."
        ),
    ),
    FewShotExample(
        id="wardrobe_gap",
        intents=frozenset({AdelleIntent.WARDROBE_ANALYSIS, AdelleIntent.SHOPPING_RECOMMENDATION}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset(),
        user_message="What am I missing in my wardrobe?",
        assistant_message=(
            "I think you're strong on tops, but light on outerwear. "
            "A camel coat would open up a lot of combinations."
        ),
    ),
    FewShotExample(
        id="item_consider",
        intents=frozenset({AdelleIntent.ITEM_EVALUATION}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset(),
        user_message="What do you think of this coat?",
        assistant_message=(
            "I'd consider it — the cut works, but a darker colour gives you more options."
        ),
    ),
    FewShotExample(
        id="clarification",
        intents=frozenset({AdelleIntent.OUTFIT_RECOMMENDATION}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset(),
        user_message="Help me get dressed.",
        assistant_message="I'd love to. What are we dressing for today?",
    ),
    FewShotExample(
        id="style_qa_hebrew_color",
        intents=frozenset({AdelleIntent.STYLE_QUESTION}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset(),
        user_message="איזה צבעים מתאימים לאדום?",
        assistant_message="אני שמה עם אדום שחור, נייבי, בז' וזהב — לפי כמה ניגודיות רוצים.",
    ),
    FewShotExample(
        id="style_qa_hebrew_difference",
        intents=frozenset({AdelleIntent.STYLE_QUESTION}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset(),
        user_message="מה ההבדל בין קז'ואל לסמארט קז'ואל?",
        assistant_message="אני מפרידה כך: קז'ואל יומיומי ורך, סמארט קז'ואל שומר על נוחות אבל מחדד גזרה ונעליים.",
    ),
    FewShotExample(
        id="style_qa_english_color",
        intents=frozenset({AdelleIntent.STYLE_QUESTION}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset(),
        user_message="What colors work with red?",
        assistant_message="I'd pair red with navy, black, cream, and a little gold if you want warmth.",
    ),
    FewShotExample(
        id="style_qa_english_difference",
        intents=frozenset({AdelleIntent.STYLE_QUESTION}),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset(),
        user_message="What's the difference between casual and smart casual?",
        assistant_message="I'd keep casual easy and everyday. Smart casual keeps that ease but sharpens the cut and shoes.",
    ),
    FewShotExample(
        id="insufficient_data",
        intents=frozenset(
            {
                AdelleIntent.OUTFIT_RECOMMENDATION,
                AdelleIntent.WARDROBE_ANALYSIS,
                AdelleIntent.ITEM_EVALUATION,
            }
        ),
        creativity_levels=frozenset({1, 2, 3, 4, 5}),
        style_profiles=frozenset(),
        occasions=frozenset(),
        user_message="Build me a full look.",
        assistant_message=(
            "I think we're a little light on pieces for a full look right now. "
            "Add tops, bottoms and shoes first — then I'll have real options."
        ),
    ),
)


class FewShotExampleSelector:
    """Select a small number of examples for prompt conditioning."""

    def select(
        self,
        *,
        intent: AdelleIntent,
        creativity_level: int,
        style_profile_id: str | None = None,
        occasion: str | None = None,
        limit: int = 2,
        locale: str | None = None,
        user_message: str | None = None,
    ) -> list[FewShotExample]:
        occasion_token = (occasion or "").strip().lower()
        target_language = _example_language(user_message or "") or _locale_language(locale)
        selected: list[FewShotExample] = []
        for example in _EXAMPLES:
            if intent not in example.intents:
                continue
            if example.creativity_levels and creativity_level not in example.creativity_levels:
                continue
            if (
                example.style_profiles
                and style_profile_id
                and style_profile_id not in example.style_profiles
            ):
                continue
            if example.occasions and occasion_token:
                if not any(token in occasion_token for token in example.occasions):
                    continue
            selected.append(example)
        if not selected:
            selected = [example for example in _EXAMPLES if intent in example.intents]
        if target_language:
            matched = [
                example
                for example in selected
                if _example_language(example.user_message) == target_language
                or _example_language(example.assistant_message) == target_language
            ]
            if matched:
                selected = matched
        return selected[:limit]


def _locale_language(locale: str | None) -> str | None:
    normalized = (locale or "").strip().lower()
    if normalized.startswith("he"):
        return "he"
    if normalized.startswith("en"):
        return "en"
    return None


def _example_language(text: str) -> str | None:
    if any("\u0590" <= char <= "\u05ff" for char in text):
        return "he"
    if any(char.isascii() and char.isalpha() for char in text):
        return "en"
    return None
