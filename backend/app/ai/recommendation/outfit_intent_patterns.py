"""Shared patterns for detecting outfit-generation requests."""

from __future__ import annotations

import re

_OUTFIT_GENERATION_PATTERN = re.compile(
    r"""
    \b(?:what\s+should\s+i\s+wear|what\s+to\s+wear|wear\s+today|help\s+me\s+get\s+dressed)\b
    |
    \b(?:dress\s+me|style\s+me)\b
    |
    \b(?:build|create|suggest|recommend|give\s+me|make\s+me|help\s+me\s+(?:build|create|put\s+together)|pick)
    (?:\s+\w+){0,8}\s+(?:outfit|look|ensemble)\b
    |
    \b(?:i\s+need|i\s+want)\s+(?:an?\s+)?(?:outfit|look)\b
    |
    \bpick\s+(?:an?\s+)?(?:outfit|look)\b
    |
    \bput\s+together(?:\s+\w+){0,6}\s*(?:outfit|look|an\s+ensemble)?\b
    |
    \b(?:complete|full|whole)\s+outfit\b
    |
    \b(?:recommend|suggest)(?:\s+\w+){0,4}\s+(?:clothes|clothing|something\s+to\s+wear)\b
    |
    \boutfit\s+for\b
    |
    \b(?:office|party|wedding|work|school|class|campus|casual|formal|evening|dinner|luxury|bold|colorful|
       attention[- ]?grabbing|statement)\s+(?:outfit|look)\b
    |
    \b(?:outfit|look)\s+for\s+(?:school|class|campus|university|college)\b
    |
    \b(?:attention[- ]?grabbing|stand\s+out|turn\s+heads|everyone\s+to\s+notice|notice\s+me)\b
    |
    \b(?:give\s+me|show\s+me)\s+(?:a\s+)?look\b
    |
    \b(?:style\s+me|dress\s+me)\s+(?:using|in|with)\b
    |
    \b(?:i\s+want|i\s+need)\s+(?:something\s+)?
       (?:colorful|bold|elegant|casual|chic|polished|refined|elevated|sophisticated)\b
    |
    \bsomething\s+(?:elegant|comfortable|casual|chic|polished)\b
    |
    \bmatch\s+(?:these\s+)?clothes\b
    |
    \boutfit\s+colou?r\s+\w+\b
    |
    \bcolou?r\s+\w+\s+(?:outfit|look)\b
    |
    \bgirls['’]?\s*night\b
    """,
    re.I | re.X,
)

# Imperative Hebrew styling language: optional 2nd-person prefix ת, gender endings,
# and common typos (באלי, משו) — not an exact-sentence list.
_HEBREW_OUTFIT_PATTERN = re.compile(
    r"""
    מה\s*ללבוש
    |
    מה\s*לשים
    |
    תלבש[יהי]?\s*אותי
    |
    תלביש[יהי]?\s*אותי
    |
    ת?בנ[הי]י?\s+(?:לי\s+)?(?:לוק|אאוטפיט|משהו|משו)
    |
    תעש[יה]\s+(?:לי\s+)?(?:לוק|אאוטפיט|משהו|משו)
    |
    תבחרי?\s+(?:לי\s+)?(?:בגדים|לוק|אאוטפיט|משהו)
    |
    תתאימ[יה]\s+(?:לי\s+)?(?:לוק|אאוטפיט)?
    |
    התאם(?:י)?\s+לי
    |
    בא\s*לי\s+(?:לוק|משהו|משו|אאוטפיט)
    |
    באלי\s+(?:לוק|משהו)
    |
    אני\s+צריכ[הא]\s+(?:לוק|אאוטפיט|משהו)
    |
    אני\s+יוצא(?:ת)?\s+.{0,24}(?:תבנ|מה\s+ללבוש|לוק)
    |
    (?:לוק|אאוטפיט|משהו).{0,20}(?:להיום|לערב|למסיב|לאירוע|לסוף)
    |
    לוק\s+ל
    |
    לעבודה
    |
    למשרד
    |
    משהו\s+(?:אלגנטי|נוח|יפה|קזואל|קז'ואל|שיק|רשמי|נועז)
    |
    תציע[יי]?\s+.{0,24}לוק
    |
    המליצ[יי]?\s+.{0,24}לוק
    |
    יש\s+לי\s+אירוע
    |
    יש\s+לי\s+דייט
    |
    דייט
    |
    בית\s+ספר
    |
    לבית\s+ספר
    |
    לחתונה
    |
    חתונה
    |
    אאוטפיט
    """,
    re.I | re.X,
)

_STYLE_KNOWLEDGE_PATTERN = re.compile(
    r"""
    מה\s+ההבדל
    |
    איזה\s+צבע\s+מתאים
    |
    האם\s+.{0,48}מתאים
    |
    מה\s+מתאים\s+ל
    |
    what'?s\s+the\s+difference
    |
    difference\s+between
    |
    what\s+colou?rs?\s+work
    |
    \bdoes\s+\w+\s+work\s+with\b
    |
    \bhow\s+can\s+i\s+make\b
    |
    \blook\s+more\s+(?:elegant|interesting|casual|polished)\b
    |
    איך\s+(?:להפוך|אני\s+יכולה\s+להפוך)
    """,
    re.I | re.X,
)

_OUTFIT_GENERATION_NEGATIVE_PATTERN = re.compile(
    r"""
    ^(?:thanks?|thank\s+you|merci|cheers)\b
    |
    \bthanks\s+for\s+(?:the|this|your)\s+(?:look|outfit|help|advice)\b
    |
    \bhow\s+do\s+i\s+look\b
    |
    \bi\s+like\s+(?:this|the|your)\s+(?:look|outfit)\b
    |
    \blove\s+this\s+(?:look|outfit)\b
    |
    \byou(?:'re|\s+are)\s+(?:amazing|cool|great|wonderful)\b
    |
    \bi\s+love\s+it\b
    """,
    re.I | re.X,
)

_OUTFIT_CONTINUATION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bfrom\s+my\s+wardrobe\b", re.I),
    re.compile(r"\b(?:in|using|with)\s+my\s+wardrobe\b", re.I),
    re.compile(r"\bbuild\s+(?:the|this|that)\s+look\b", re.I),
    re.compile(r"\bcreate\s+(?:the|this|that)\s+look\b", re.I),
    re.compile(r"\buse\s+(?:what|something)\s+(?:i|we)\s+have\b", re.I),
    re.compile(r"\bwhat\s+(?:do|can)\s+i\s+wear\s+from\s+my\s+wardrobe\b", re.I),
    re.compile(r"\b(?:only|just)\s+(?:use|from)\s+my\s+wardrobe\b", re.I),
)

_SPECIFIC_OCCASION_MARKERS: tuple[str, ...] = (
    " for ",
    " to ",
    "wear to",
    "wear for",
    "outfit for",
    "look for",
    "tonight",
    "today",
    "tomorrow",
    "היום",
    "מחר",
    "הערב",
    "לערב",
    "חתונה",
    "אירוע",
    "סוף השבוע",
    "מסיבה",
    "מסיבת",
    "חברות",
    "office",
    "wedding",
    "party",
    "work",
    "dinner",
    "date",
    "vacation",
    "weekend",
    "formal",
    "evening",
    "bride",
    "groom",
    "girls night",
    "girls' night",
    "night out",
    "דייט",
    "date",
    "classy",
    "school",
    "class",
    "campus",
    "university",
    "college",
    "בית ספר",
    "לבית ספר",
)


def is_style_knowledge_question(message: str) -> bool:
    """Return True for fashion theory / pairing questions that are not wardrobe actions."""
    normalized = message.strip().lower()
    if not normalized:
        return False
    if _STYLE_KNOWLEDGE_PATTERN.search(normalized) and not _HEBREW_OUTFIT_PATTERN.search(normalized):
        if not _OUTFIT_GENERATION_PATTERN.search(normalized):
            return True
    return False


def is_outfit_generation_request(message: str) -> bool:
    """Return True when the user is asking Adèle to build an outfit from their wardrobe."""
    normalized = message.strip().lower()
    if not normalized:
        return False
    if is_style_knowledge_question(normalized):
        return False
    if _OUTFIT_GENERATION_NEGATIVE_PATTERN.search(normalized):
        return False
    return bool(
        _OUTFIT_GENERATION_PATTERN.search(normalized)
        or _HEBREW_OUTFIT_PATTERN.search(normalized)
    )


def is_outfit_continuation_request(message: str) -> bool:
    """Return True when the user is continuing an in-progress outfit consultation."""
    normalized = message.strip()
    if not normalized:
        return False
    return any(pattern.search(normalized) for pattern in _OUTFIT_CONTINUATION_PATTERNS)


def is_vague_outfit_generation_request(message: str) -> bool:
    """Return True when an outfit request lacks an explicit occasion or destination."""
    if not is_outfit_generation_request(message):
        return False
    if is_outfit_continuation_request(message):
        return False
    normalized = message.strip().lower()
    return not any(marker in normalized for marker in _SPECIFIC_OCCASION_MARKERS)
