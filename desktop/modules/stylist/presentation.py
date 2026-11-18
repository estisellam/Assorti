"""Luxury stylist presentation — hide technical metadata from end users."""

from __future__ import annotations

import os
import re
from typing import Any

DEVELOPER_MODE = os.environ.get("ASSORTI_DEVELOPER_MODE", "").lower() in {"1", "true", "yes"}

_STYLE_LABELS: dict[str, str] = {
    "quiet_luxury": "Elegant",
    "old_money": "Classic",
    "parisian_chic": "Elegant",
    "minimal": "Minimalist",
    "minimalist": "Minimalist",
    "classic": "Classic",
    "modern": "Modern",
    "smart_casual": "Modern",
    "business": "Classic",
    "business_professional": "Classic",
    "bold": "Bold",
    "very_bold": "Very Bold",
    "very_bolder": "Very Bold",
    "editorial": "Statement",
    "romantic": "Elegant",
    "boho": "Modern",
    "streetwear": "Modern",
    "scandinavian": "Minimalist",
    "colorful": "Bold",
}

_OCCASION_LABELS: dict[str, str] = {
    "wedding": "Wedding",
    "work": "Office",
    "office": "Office",
    "business": "Office",
    "dinner": "Evening",
    "evening": "Evening",
    "party": "Party",
    "casual": "Casual",
    "formal": "Formal",
    "vacation": "Vacation",
    "cocktail": "Cocktail",
}

_NEUTRAL_COLORS = frozenset(
    {"white", "cream", "beige", "black", "navy", "grey", "gray", "neutral", "ivory", "tan", "camel"}
)

_DETAIL_REQUEST_PATTERNS: tuple[str, ...] = (
    "explain why",
    "why did you choose",
    "why did you pick",
    "why this outfit",
    "why these pieces",
    "tell me more about why",
    "break down why",
)

_FASHION_THEORY_TOKENS: tuple[str, ...] = (
    "analogous",
    "split complementary",
    "complementary palette",
    "triadic",
    "monochromatic",
    "quiet luxury",
    "color harmony",
    "harmony score",
    "composition score",
    "fashion evaluation",
    "color theory",
    "texture harmony",
    "visual balance score",
    "editorial impact",
)

_PRINCIPLE_BULLETS: dict[str, str] = {
    "Statement Piece Balance": "The statement piece draws the eye with control.",
    "Neutral Harmony": "Neutrals keep the look elegant and balanced.",
    "Visual Balance": "The proportions feel visually balanced.",
    "Boldness preference": "The look has presence without losing refinement.",
    "Occasion Fit": "Perfect for the occasion.",
    "Wedding Guest Dress Code": "Appropriate for a wedding setting.",
}

_GAP_RECOMMENDATIONS: dict[str, str] = {
    "missing_formal_wear": (
        "Your wardrobe would benefit from one elegant blazer or tailored trousers."
    ),
    "missing_casual_ware": (
        "A relaxed knit or easy trouser would make everyday dressing feel effortless."
    ),
    "missing_casual_wear": (
        "A relaxed knit or easy trouser would make everyday dressing feel effortless."
    ),
    "color_imbalance": (
        "Adding navy or deep green would make your wardrobe much easier to combine."
    ),
    "missing_category": (
        "A versatile foundation piece in this category would unlock many more outfits."
    ),
    "missing_seasonal": (
        "One or two pieces for this season would keep your wardrobe feeling current."
    ),
    "duplicate_category": (
        "You have depth here — investing in a contrasting category would add more variety."
    ),
    "wardrobe_balance": (
        "Balancing statement pieces with quiet basics would make dressing feel more intuitive."
    ),
}

_GENERIC_OUTFIT_LEADS = (
    "i'd go with this look",
    "i would go with this look",
    "here is your look",
    "here's your look",
)


def is_developer_mode() -> bool:
    """Return True when technical recommendation metadata may be shown."""
    return DEVELOPER_MODE


def format_style_label(value: str | None) -> str | None:
    """Map backend style identifiers to natural stylist labels."""
    if not value:
        return None
    normalized = value.strip().lower().replace("-", "_")
    if normalized in _STYLE_LABELS:
        return _STYLE_LABELS[normalized]
    cleaned = normalized.replace("_", " ")
    if cleaned in {"very bolder", "very bold"}:
        return "Very Bold"
    return cleaned.title()


def format_occasion_label(value: str | None) -> str | None:
    """Map backend occasion identifiers to natural labels."""
    if not value:
        return None
    normalized = value.strip().lower().replace("-", "_")
    return _OCCASION_LABELS.get(normalized, normalized.replace("_", " ").title())


def build_outfit_title(
    *,
    style_label: str | None,
    occasion: str | None,
) -> str:
    """Build a curated outfit title for the generated look card."""
    style = format_style_label(style_label)
    event = format_occasion_label(occasion)
    if style and event:
        return f"{style} {event} Look"
    if event:
        return f"{event} Look"
    if style:
        return f"{style} Look"
    return "Your Look"


def wants_detailed_explanation(content: str) -> bool:
    """Return True when the user explicitly asks for deeper fashion reasoning."""
    lowered = content.strip().lower()
    if not lowered:
        return False
    return any(pattern in lowered for pattern in _DETAIL_REQUEST_PATTERNS)


def _is_fashion_theory(text: str) -> bool:
    """Return True when copy reads like backend fashion theory rather than stylist advice."""
    lowered = text.strip().lower()
    if not lowered:
        return False
    return any(token in lowered for token in _FASHION_THEORY_TOKENS)


def _truncate_sentence(text: str, *, max_words: int = 14) -> str:
    """Keep bullets to a single concise sentence."""
    cleaned = re.sub(r"\s+", " ", text.strip()).rstrip(".")
    if not cleaned:
        return ""
    words = cleaned.split()
    if len(words) <= max_words:
        return cleaned[0].upper() + cleaned[1:] + "." if cleaned else ""
    shortened = " ".join(words[:max_words]).rstrip(",;:")
    return shortened[0].upper() + shortened[1:] + "."


def _first_sentence(text: str) -> str:
    """Return the first sentence from assistant copy."""
    cleaned = re.sub(r"\s+", " ", text.strip())
    if not cleaned:
        return ""
    match = re.split(r"(?<=[.!?])\s+", cleaned, maxsplit=1)
    sentence = match[0].strip()
    if sentence and sentence[-1] not in ".!?":
        sentence += "."
    return sentence


def _garment_role(category: str, name: str) -> str:
    label = f"{category} {name}".lower()
    if any(token in label for token in ("shoe", "heel", "boot", "sneaker", "loafer", "sandal")):
        return "shoe"
    if any(token in label for token in ("jacket", "blazer", "coat", "outer")):
        return "outer"
    if any(token in label for token in ("dress", "gown", "jumpsuit")):
        return "dress"
    if any(token in label for token in ("skirt", "trouser", "pant", "jean", "short", "bottom")):
        return "bottom"
    return "top"


def _is_neutral_color(color: str) -> bool:
    return color.strip().lower() in _NEUTRAL_COLORS


def _outfit_items(
    generated_outfit: dict[str, Any] | None,
    items_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    if not generated_outfit:
        return []
    items: list[dict[str, Any]] = []
    for item_id in generated_outfit.get("item_ids") or []:
        item = items_by_id.get(str(item_id))
        if item:
            items.append(item)
    return items


def _has_statement_shoe(items: list[dict[str, Any]]) -> bool:
    for item in items:
        role = _garment_role(str(item.get("category_name") or ""), str(item.get("name") or ""))
        if role != "shoe":
            continue
        color = str(item.get("color") or "").lower()
        name = str(item.get("name") or "").lower()
        if not _is_neutral_color(color) or any(
            token in name for token in ("zebra", "leopard", "print", "metallic", "red", "pink")
        ):
            return True
    return False


def build_garment_stylist_note(
    item: dict[str, Any] | None,
    *,
    outfit_items: list[dict[str, Any]] | None = None,
) -> str:
    """Create a natural stylist note for one garment within an outfit."""
    if not item:
        return "A considered piece from your wardrobe."
    name = str(item.get("name") or "This piece").strip()
    color = str(item.get("color") or "").strip()
    category = str(item.get("category_name") or item.get("category") or "").strip()
    role = _garment_role(category, name)
    statement_shoe = _has_statement_shoe(outfit_items or [])
    lowered_name = name.lower()

    if role == "outer":
        return "This tailored jacket creates structure and balances the softer silhouette."
    if role == "bottom" and statement_shoe:
        if _is_neutral_color(color):
            return "The neutral skirt allows the statement shoes to remain the visual focus."
        return f"The {name.lower()} grounds the look while letting your footwear shine."
    if role == "shoe":
        if any(token in lowered_name for token in ("zebra", "leopard", "print")):
            return "The zebra heels introduce personality while keeping the outfit elegant."
        if statement_shoe:
            return f"The {name.lower()} introduce personality while keeping the outfit elegant."
        return f"The {name.lower()} finish the outfit with quiet confidence."
    if role == "dress":
        return f"The {name.lower()} creates a cohesive silhouette that feels intentionally curated."
    if color:
        return f"The {color.lower()} {name.lower()} completes the outfit beautifully."
    return f"The {name} completes the outfit beautifully."


def humanize_principle(principle: str, *, allow_theory: bool = False) -> str:
    """Convert backend principles into luxury summary bullets."""
    cleaned = principle.strip()
    if not cleaned:
        return ""
    if not allow_theory and _is_fashion_theory(cleaned):
        return ""
    if cleaned in _PRINCIPLE_BULLETS:
        return _PRINCIPLE_BULLETS[cleaned]
    if "statement" in cleaned.lower():
        return "The statement piece draws the eye with control."
    if "neutral" in cleaned.lower():
        return "Neutrals keep the look elegant and balanced."
    if "wedding" in cleaned.lower():
        return "Perfect for a wedding."
    if "color" in cleaned.lower() and not allow_theory:
        return ""
    if "luxury" in cleaned.lower() and not allow_theory:
        return ""
    if _looks_technical(cleaned):
        return ""
    return _truncate_sentence(cleaned.rstrip("."))


def build_outfit_summary_bullets(
    generated_outfit: dict[str, Any],
    *,
    items_by_id: dict[str, dict[str, Any]],
    detail_mode: bool = False,
) -> list[str]:
    """Build concise stylist bullets for why the outfit works."""
    bullets: list[str] = []
    items = _outfit_items(generated_outfit, items_by_id)
    statement_shoe = _has_statement_shoe(items)

    outer = next(
        (
            item
            for item in items
            if _garment_role(str(item.get("category_name") or ""), str(item.get("name") or ""))
            == "outer"
        ),
        None,
    )
    shoes = next(
        (
            item
            for item in items
            if _garment_role(str(item.get("category_name") or ""), str(item.get("name") or ""))
            == "shoe"
        ),
        None,
    )
    bottom = next(
        (
            item
            for item in items
            if _garment_role(str(item.get("category_name") or ""), str(item.get("name") or ""))
            == "bottom"
        ),
        None,
    )

    if outer:
        outer_name = str(outer.get("name") or "jacket").lower()
        if any(token in outer_name for token in ("jacket", "blazer", "coat")):
            bullets.append("The tailored jacket creates elegant structure.")
        else:
            bullets.append(f"The {outer_name} adds polished structure to the silhouette.")

    if shoes and statement_shoe:
        shoe_name = str(shoes.get("name") or "heels").lower()
        if "zebra" in shoe_name:
            bullets.append("The zebra heels add personality without overpowering the look.")
        else:
            bullets.append(f"The {shoe_name} add personality without overpowering the look.")

    dress = next(
        (
            item
            for item in items
            if _garment_role(str(item.get("category_name") or ""), str(item.get("name") or ""))
            == "dress"
        ),
        None,
    )
    if dress:
        dress_name = str(dress.get("name") or "dress").lower()
        color = str(dress.get("color") or "").strip()
        if color and not _is_neutral_color(color):
            bullets.append(f"The {color.lower()} {dress_name} creates a confident focal point.")
        else:
            bullets.append(f"The {dress_name} creates a confident focal point.")

    if bottom and _is_neutral_color(str(bottom.get("color") or "")):
        bottom_name = str(bottom.get("name") or "piece").lower()
        if "skirt" in bottom_name:
            bullets.append("The neutral skirt keeps the outfit balanced.")
        else:
            bullets.append("The contrast keeps the outfit balanced.")

    if len(bullets) < 3 and len(bullets) < 2:
        reasoning = str(generated_outfit.get("reasoning_summary") or "").strip()
        if reasoning and not _looks_technical(reasoning) and not _is_fashion_theory(reasoning):
            note = _truncate_sentence(reasoning)
            if note and note not in bullets:
                bullets.append(note)

    if len(bullets) < 3 and len(bullets) < 2:
        for principle in generated_outfit.get("applied_principles") or []:
            note = humanize_principle(str(principle), allow_theory=detail_mode)
            if note and note not in bullets:
                bullets.append(note)
            if len(bullets) >= 3:
                break

    if len(bullets) < 2:
        occasion = format_occasion_label(str(generated_outfit.get("occasion") or ""))
        if occasion:
            occasion_bullet = f"Perfect for {occasion.lower()}."
            if occasion_bullet not in bullets:
                bullets.append(occasion_bullet)

    if not bullets:
        bullets.append("The combination feels polished, intentional, and very you.")

    return [_truncate_sentence(bullet) for bullet in bullets[:3] if bullet]


def build_selected_piece_description(
    item: dict[str, Any],
    *,
    outfit_items: list[dict[str, Any]] | None = None,
) -> str:
    """Return a compact garment note for the selected-pieces list."""
    if not item:
        return "A considered piece from your wardrobe."
    name = str(item.get("name") or "Piece").strip()
    color = str(item.get("color") or "").strip()
    category = str(item.get("category_name") or item.get("category") or "").strip()
    role = _garment_role(category, name)
    statement_shoe = _has_statement_shoe(outfit_items or [])
    lowered_name = name.lower()

    if role == "dress":
        if color and not _is_neutral_color(color):
            return "Elegant silhouette with a vibrant statement color."
        return "A refined silhouette that anchors the entire look."
    if role == "shoe":
        if any(token in lowered_name for token in ("zebra", "leopard", "print")):
            return "Adds texture and personality while remaining sophisticated."
        if statement_shoe:
            return "Introduces personality while keeping the outfit elegant."
        return "Finishes the outfit with quiet confidence."
    if role == "outer":
        return "Creates structure and balances the softer silhouette."
    if role == "bottom" and statement_shoe:
        if _is_neutral_color(color):
            return "A neutral base that lets your statement pieces shine."
        return "Grounds the look while letting your footwear lead."
    if color:
        return f"A {color.lower()} tone that completes the outfit beautifully."
    return "Completes the outfit beautifully."


def build_selected_pieces_notes(
    generated_outfit: dict[str, Any],
    *,
    items_by_id: dict[str, dict[str, Any]],
) -> list[tuple[str, str]]:
    """Return compact text notes for each selected garment."""
    items = _outfit_items(generated_outfit, items_by_id)
    notes: list[tuple[str, str]] = []
    for item in items:
        name = str(item.get("name") or "Piece")
        note = build_selected_piece_description(item, outfit_items=items)
        notes.append((name, note))
    return notes


def build_styling_tip(
    generated_outfit: dict[str, Any],
    *,
    items_by_id: dict[str, dict[str, Any]],
) -> str | None:
    """Return one optional finishing tip when it adds value."""
    items = _outfit_items(generated_outfit, items_by_id)
    occasion = format_occasion_label(str(generated_outfit.get("occasion") or ""))
    style = format_style_label(str(generated_outfit.get("style_label") or ""))
    has_statement_shoe = _has_statement_shoe(items)
    has_dress = any(
        _garment_role(str(item.get("category_name") or ""), str(item.get("name") or "")) == "dress"
        for item in items
    )

    if occasion in {"Wedding", "Formal", "Evening"}:
        return "Delicate jewelry and a sleek hairstyle would complete the look beautifully."
    if occasion == "Office" and not has_statement_shoe:
        return "Keep accessories minimal — a structured bag and clean hair will finish it effortlessly."
    if style in {"Bold", "Very Bold", "Statement"} and has_statement_shoe:
        return "Let the shoes lead — keep everything else quietly refined."
    if has_dress and occasion in {"Party", "Cocktail", "Dinner"}:
        return "A clutch and one statement earring would elevate this without competing with the dress."
    return None


def build_detailed_garment_notes(
    generated_outfit: dict[str, Any],
    *,
    items_by_id: dict[str, dict[str, Any]],
) -> list[tuple[str, str]]:
    """Return per-garment notes for detail mode only."""
    items = _outfit_items(generated_outfit, items_by_id)
    notes: list[tuple[str, str]] = []
    for item in items:
        name = str(item.get("name") or "Piece")
        note = build_garment_stylist_note(item, outfit_items=items)
        notes.append((name, note))
    return notes


def build_item_explanation_lines(recommendation: dict[str, Any]) -> list[str]:
    """Build natural stylist notes for item recommendations."""
    explanation = str(recommendation.get("explanation") or "").strip()
    if explanation and not _looks_technical(explanation):
        return [explanation]
    return ["Selected because it complements your wardrobe and the occasion beautifully."]


def build_wardrobe_gap_recommendation(gap: dict[str, Any]) -> tuple[str, str, str | None, str | None]:
    """Return a stylist-facing title, recommendation, and optional action for a wardrobe gap."""
    curated_title = str(gap.get("title") or "").strip()
    curated_description = str(gap.get("description") or "").strip()
    action_label = str(gap.get("action_label") or "").strip() or None
    action_prompt = str(gap.get("action_prompt") or "").strip() or None

    if curated_title and curated_description:
        recommendation = curated_description if curated_description.endswith(".") else curated_description + "."
        return curated_title, recommendation, action_label, action_prompt

    gap_type = str(gap.get("gap_type") or "gap").lower().replace("-", "_")
    description = str(gap.get("description") or "").strip()
    category = str(gap.get("category") or "").strip()
    color = str(gap.get("color") or "").strip()

    recommendation = _GAP_RECOMMENDATIONS.get(gap_type, "")
    if not recommendation and description and not _looks_technical(description):
        recommendation = description.rstrip(".") + "."
    if not recommendation:
        if gap_type == "missing_category" and category:
            recommendation = (
                f"Adding a versatile {category.lower()} would unlock many more combinations."
            )
        elif gap_type == "color_imbalance" and color:
            recommendation = (
                f"Adding more {color.lower()} would make your wardrobe much easier to combine."
            )
        else:
            recommendation = "A considered addition here would make dressing feel more effortless."

    if not recommendation.endswith("."):
        recommendation += "."

    title = _gap_title(gap_type, category=category, color=color)
    return title, recommendation, action_label, action_prompt


def _gap_title(gap_type: str, *, category: str = "", color: str = "") -> str:
    if gap_type == "missing_formal_wear":
        return "Elevate your formal options"
    if gap_type in {"missing_casual_wear", "missing_casual_ware"}:
        return "Ease into everyday dressing"
    if gap_type == "color_imbalance":
        return "Strengthen your palette"
    if gap_type == "missing_category" and category:
        return f"Build around {category.lower()}"
    if gap_type == "missing_seasonal":
        return "Season-ready essentials"
    if gap_type == "duplicate_category":
        return "Add contrast"
    if gap_type == "wardrobe_balance":
        return "Balance your wardrobe"
    return "Stylist note"


def build_wardrobe_analysis_intro(
    *,
    displayed_count: int,
    total_count: int | None = None,
) -> str:
    """Short introduction when structured wardrobe insight cards are shown."""
    count = displayed_count if displayed_count > 0 else (total_count or 0)
    if count <= 0:
        return "Your wardrobe is already well balanced — a few refinements could elevate it further."
    if count == 1:
        return "I found one improvement that would make your wardrobe more versatile."
    if count == 2:
        return "I found two improvements that would make your wardrobe more versatile."
    return "I found three improvements that would make your wardrobe much more versatile."


def build_editorial_outfit_intro(
    *,
    content: str,
    generated_outfit: dict[str, Any],
    items_by_id: dict[str, dict[str, Any]],
) -> str:
    """Replace generic assistant leads with a short editorial stylist line."""
    _ = items_by_id
    if not _is_generic_outfit_lead(content):
        sentences = [
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?])\s+", content.strip())
            if sentence.strip() and not _looks_technical(sentence.strip())
        ]
        if sentences:
            intro = " ".join(sentences[:2])
            if intro and intro[-1] not in ".!?":
                intro += "."
            return intro

    occasion = format_occasion_label(str(generated_outfit.get("occasion") or ""))
    style = format_style_label(str(generated_outfit.get("style_label") or ""))

    if occasion:
        return (
            f"For {occasion.lower()}, I'd choose this look because it feels polished "
            "while still showing personality."
        )
    if style:
        return f"A {style.lower()} direction that feels intentional and very you."
    return "This feels polished, intentional, and quietly confident."


def present_assistant_message(
    content: str,
    payload: dict[str, Any],
    *,
    items_by_id: dict[str, dict[str, Any]],
) -> str:
    """Prepare assistant copy for display — concise, non-duplicative, stylist-led."""
    generated_outfit = payload.get("generated_outfit")
    gaps = list((payload.get("wardrobe_gaps") or {}).get("gaps") or [])
    wardrobe_gaps = payload.get("wardrobe_gaps") or {}

    if generated_outfit:
        return build_editorial_outfit_intro(
            content=content,
            generated_outfit=generated_outfit,
            items_by_id=items_by_id,
        )

    if gaps:
        return build_wardrobe_analysis_intro(
            displayed_count=len(gaps),
            total_count=int(wardrobe_gaps.get("total_insight_count") or len(gaps)),
        )

    cleaned = _strip_technical_phrases(content.strip())
    if cleaned and not _looks_technical(cleaned):
        return cleaned
    if content.strip() and not _looks_technical(content.strip()):
        return _first_sentence(content.strip())
    return "Happy to help — tell me a little more about the mood or occasion you have in mind."


def _is_generic_outfit_lead(content: str) -> bool:
    lowered = content.strip().lower()
    if not lowered:
        return True
    return any(lead in lowered for lead in _GENERIC_OUTFIT_LEADS)


def _strip_technical_phrases(content: str) -> str:
    if _looks_technical(content):
        return ""
    lines = [line.strip() for line in re.split(r"\n+", content) if line.strip()]
    if len(lines) <= 1:
        return content
    return lines[0]


def _looks_technical(text: str) -> bool:
    lowered = text.lower()
    blocked_tokens = (
        "llm",
        "engine",
        "score",
        "penalty",
        "ranking",
        "candidate",
        "confidence",
        "generated_from",
        "reasoning_agent",
        "outfit_engine",
        "weight_profile",
        "source:",
        "analogous",
        "split complementary",
        "triadic",
        "monochromatic palette",
        "harmony score",
        "composition score",
        "fashion evaluation",
        "color composition",
        "fashion intelligence",
        "mixed style",
        "overall score",
        "style score",
        "color score",
        "intelligence score",
        "evaluation",
        "diagnostic",
        "weight profile",
        "fashion score",
        "module_id",
        "dimension",
    )
    return any(token in lowered for token in blocked_tokens) or _is_fashion_theory(text)


def sanitize_match_factors(factors: list[Any]) -> list[str]:
    """Hide internal match factor keys from end users."""
    if is_developer_mode():
        return [str(entry) for entry in factors]
    friendly = {
        "llm_reasoning": "Stylist selection",
        "classic_combination": "Classic combination",
        "color_harmony": "Color harmony",
        "occasion_fit": "Occasion fit",
    }
    return [friendly.get(str(entry), "Curated for you") for entry in factors]
