"""Score garment and outfit alignment with a requested style profile."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.ai.recommendation.metadata_resolver import resolve_garment_metadata
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.style_knowledge.schemas import StyleProfile
from app.ai.style_knowledge.style_registry import get_style_profile


@dataclass(frozen=True)
class StyleProfileFitResult:
    """How strongly one garment expresses a requested style."""

    score: float
    confidence: float
    matched_cues: tuple[str, ...] = ()
    mismatched_cues: tuple[str, ...] = ()


@dataclass(frozen=True)
class StyleWardrobeAssessment:
    """Wardrobe-level coverage for a requested style."""

    style_id: str
    strong_matches: int
    weak_matches: int
    unmatched: int
    is_limited: bool
    missing_cues: tuple[str, ...] = ()


def _normalize_style_id(style: str | None) -> str:
    return (style or "").strip().lower().replace("-", "_").replace(" ", "_")


def _tokenize_phrase(phrase: str) -> set[str]:
    return {token for token in re.split(r"[\s/_-]+", phrase.lower()) if token}


def _text_blob(item: WardrobeItemContext, metadata: object) -> str:
    parts = [
        item.category,
        item.name,
        getattr(metadata, "material", None) or "",
        getattr(metadata, "texture", None) or "",
        getattr(metadata, "fit", None) or "",
        getattr(metadata, "length", None) or "",
        getattr(metadata, "primary_color", None) or item.color or "",
        " ".join(getattr(metadata, "secondary_colors", []) or []),
        " ".join(item.tags or []),
    ]
    return " ".join(part for part in parts if part).lower()


def _phrase_matches_text(phrase: str, text: str) -> bool:
    normalized = phrase.strip().lower()
    if not normalized:
        return False
    if normalized in text:
        return True
    tokens = _tokenize_phrase(normalized)
    if not tokens:
        return False
    return tokens.issubset(_tokenize_phrase(text))


def score_brief_item_style_fit(
    item_data: dict[str, str],
    style_id: str | None,
) -> StyleProfileFitResult:
    """Score a serialized candidate item against a requested style profile."""
    from uuid import uuid4

    from app.ai.schemas.wardrobe_context import WardrobeItemContext

    tags = [
        token.strip()
        for token in str(item_data.get("style_profiles") or "").split(",")
        if token.strip()
    ]
    top_style = str(item_data.get("style") or "").strip()
    if top_style and top_style not in tags:
        tags.append(top_style)
    item = WardrobeItemContext(
        id=uuid4(),
        name=str(item_data.get("name") or "piece"),
        category=str(item_data.get("category") or ""),
        color=str(item_data.get("color") or ""),
        tags=tags,
    )
    metadata = resolve_garment_metadata(item)
    if item_data.get("material") and not metadata.material:
        metadata = metadata.model_copy(update={"material": item_data["material"]})
    if item_data.get("fit") and not metadata.fit:
        metadata = metadata.model_copy(update={"fit": item_data["fit"]})
    if item_data.get("length") and not metadata.length:
        metadata = metadata.model_copy(update={"length": item_data["length"]})
    return _score_with_metadata(item, metadata, style_id)


def _score_with_metadata(
    item: WardrobeItemContext,
    metadata: object,
    style_id: str | None,
) -> StyleProfileFitResult:
    normalized_style = _normalize_style_id(style_id)
    if not normalized_style:
        return StyleProfileFitResult(score=0.0, confidence=0.0)

    profile = get_style_profile(normalized_style)
    text = _text_blob(item, metadata)
    matched: list[str] = []
    mismatched: list[str] = []
    score = 0.0
    confidence = 0.35

    metadata_styles = getattr(metadata, "style_profiles", []) or []
    if metadata_styles:
        confidence = 0.75
        for entry in metadata_styles:
            entry_style = entry.value.lower().replace(" ", "_")
            if normalized_style in entry_style or entry_style in normalized_style:
                score += 2.5 + (entry.confidence * 2.0)
                matched.append(f"metadata_style:{entry.value}")
                break
        else:
            if profile is not None:
                top = metadata.top_style() if hasattr(metadata, "top_style") else None
                if top and top.replace(" ", "_") != normalized_style:
                    score -= 0.75
                    mismatched.append(f"metadata_style:{top}")
    else:
        confidence = 0.45

    if profile is None:
        return StyleProfileFitResult(score=round(score, 3), confidence=confidence, matched_cues=tuple(matched), mismatched_cues=tuple(mismatched))

    item_color = (getattr(metadata, "primary_color", None) or item.color or "").lower()
    for preferred in profile.preferred_colors:
        if preferred.lower() in item_color or item_color in preferred.lower():
            score += 1.5
            matched.append(f"color:{preferred}")
            break

    for category in profile.preferred_categories:
        if _phrase_matches_text(category, text):
            score += 1.75
            matched.append(f"category:{category}")
            break

    for material in profile.preferred_materials:
        if material.lower() in text:
            score += 1.5
            matched.append(f"material:{material}")
            break

    for silhouette in profile.preferred_silhouettes:
        if silhouette.lower() in text:
            score += 1.25
            matched.append(f"silhouette:{silhouette}")
            break

    for conflict_id in profile.style_conflicts:
        conflict_profile = get_style_profile(conflict_id)
        if conflict_profile is None:
            continue
        for category in conflict_profile.preferred_categories:
            if _phrase_matches_text(category, text):
                score -= 1.25
                mismatched.append(f"conflict:{conflict_id}:{category}")
                break

    return StyleProfileFitResult(
        score=round(score, 3),
        confidence=confidence,
        matched_cues=tuple(matched),
        mismatched_cues=tuple(mismatched),
    )


def score_garment_style_fit(
    item: WardrobeItemContext,
    style_id: str | None,
) -> StyleProfileFitResult:
    """Score one garment against a requested style profile."""
    metadata = resolve_garment_metadata(item)
    return _score_with_metadata(item, metadata, style_id)


def score_outfit_style_fit(
    pieces: tuple[WardrobeItemContext, ...],
    style_id: str | None,
) -> StyleProfileFitResult:
    """Aggregate style fit across an outfit."""
    if not pieces or not style_id:
        return StyleProfileFitResult(score=0.0, confidence=0.0)

    item_scores = [score_garment_style_fit(item, style_id) for item in pieces]
    if not item_scores:
        return StyleProfileFitResult(score=0.0, confidence=0.0)

    average = sum(entry.score for entry in item_scores) / len(item_scores)
    strong_matches = sum(1 for entry in item_scores if entry.score >= 2.0)
    weak_matches = sum(1 for entry in item_scores if 0.0 < entry.score < 2.0)
    unmatched = sum(1 for entry in item_scores if entry.score <= 0.0)
    matched = tuple(
        dict.fromkeys(cue for entry in item_scores for cue in entry.matched_cues)
    )
    mismatched = tuple(
        dict.fromkeys(cue for entry in item_scores for cue in entry.mismatched_cues)
    )
    coverage_ratio = strong_matches / len(item_scores)
    score = average + (coverage_ratio * 2.5)
    if unmatched and strong_matches == 0:
        score -= 1.5
    confidence = min(0.95, sum(entry.confidence for entry in item_scores) / len(item_scores))
    return StyleProfileFitResult(
        score=round(score, 3),
        confidence=round(confidence, 3),
        matched_cues=matched,
        mismatched_cues=mismatched,
    )


def assess_style_wardrobe_coverage(
    *,
    style_id: str | None,
    wardrobe_items: list[WardrobeItemContext],
    strong_threshold: float = 2.0,
) -> StyleWardrobeAssessment | None:
    """Summarize how many wardrobe pieces can support a requested style."""
    normalized = _normalize_style_id(style_id)
    if not normalized:
        return None

    profile = get_style_profile(normalized)
    strong = 0
    weak = 0
    unmatched = 0
    for item in wardrobe_items:
        fit = score_garment_style_fit(item, normalized)
        if fit.score >= strong_threshold:
            strong += 1
        elif fit.score > 0:
            weak += 1
        else:
            unmatched += 1

    missing: list[str] = []
    if profile is not None and strong == 0:
        if profile.preferred_categories:
            missing.append(profile.preferred_categories[0])
        if profile.preferred_materials:
            missing.append(f"{profile.preferred_materials[0]} pieces")
        if profile.preferred_colors:
            missing.append(f"{profile.name} palette tones")

    return StyleWardrobeAssessment(
        style_id=normalized,
        strong_matches=strong,
        weak_matches=weak,
        unmatched=unmatched,
        is_limited=strong < 2,
        missing_cues=tuple(missing),
    )


def style_wardrobe_gap_message(
    *,
    style_id: str,
    assessment: StyleWardrobeAssessment,
    weak_item_names: tuple[str, ...] = (),
) -> str:
    """Explain when the wardrobe has limited inventory for the requested style."""
    profile = get_style_profile(style_id)
    style_name = profile.name if profile is not None else style_id.replace("_", " ").title()
    if assessment.strong_matches == 0:
        lead = (
            f"Your wardrobe has very few pieces that read clearly as {style_name}, "
            "so this is the closest direction I could build from what you already own."
        )
    else:
        lead = (
            f"Your wardrobe has limited {style_name} pieces, so this look stays close to the request "
            "but may not feel fully on-aesthetic."
        )
    if assessment.missing_cues:
        lead += f" Stronger {style_name} results would need something like {', '.join(assessment.missing_cues[:3])}."
    if weak_item_names:
        lead += f" These pieces pulled the look away from {style_name}: {', '.join(weak_item_names[:3])}."
    return lead


__all__ = [
    "StyleProfileFitResult",
    "StyleWardrobeAssessment",
    "assess_style_wardrobe_coverage",
    "score_brief_item_style_fit",
    "score_garment_style_fit",
    "score_outfit_style_fit",
    "style_wardrobe_gap_message",
]
