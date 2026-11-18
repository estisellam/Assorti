"""Slice professional knowledge modules for a specific context."""

from __future__ import annotations

from app.ai.fashion_knowledge.schemas import (
    KnowledgeEvaluationContext,
    ProfessionalKnowledgeModule,
    RetrievedKnowledgeSlice,
)


def slice_module_for_context(
    module: ProfessionalKnowledgeModule,
    context: KnowledgeEvaluationContext,
) -> RetrievedKnowledgeSlice:
    """Return only the knowledge entries relevant to the current request."""
    occasion = _normalize(context.occasion)
    season = _normalize(context.season)
    style = _normalize(context.style)

    concepts = _filter_items(module.concepts, occasion=occasion, season=season, style=style)
    principles = _filter_items(module.principles, occasion=occasion, season=season, style=style)
    practical_rules = _filter_items(
        module.practical_rules,
        occasion=occasion,
        season=season,
        style=style,
    )
    evaluation_rules = _filter_items(
        module.evaluation_rules,
        occasion=occasion,
        season=season,
        style=style,
    )
    examples = _filter_items(module.examples, occasion=occasion, season=season, style=style)
    exceptions = _filter_items(module.exceptions, occasion=occasion, season=season, style=style)

    styles = [
        profile
        for profile in module.styles
        if _matches_style(profile.id, style) or _matches_style(profile.name, style)
    ]
    if not styles and style:
        styles = [
            profile
            for profile in module.styles
            if any(token in style for token in _style_tokens(profile.id))
        ]
    if not styles and module.styles and style:
        styles = module.styles[:1]

    fabrics = [
        fabric
        for fabric in module.fabrics
        if not season
        or any(season in entry.lower() for entry in fabric.seasons)
        or any(entry.lower() in context.candidate_materials for entry in (fabric.id, fabric.name))
    ]
    if not fabrics and context.candidate_materials:
        fabrics = [
            fabric
            for fabric in module.fabrics
            if fabric.id in context.candidate_materials
            or fabric.name.lower() in context.candidate_materials
        ][:3]

    dress_codes = [
        code
        for code in module.dress_codes
        if occasion and (code.id in occasion or code.name.lower() in occasion)
    ]
    if not dress_codes and occasion and module.dress_codes:
        dress_codes = [module.dress_codes[0]]

    if module.module_id == "color_theory" and not principles:
        principles = module.principles[:6]
    if module.module_id == "style_theory" and not styles and module.styles:
        styles = [module.styles[0]]

    return RetrievedKnowledgeSlice(
        module_id=module.module_id,
        name=module.name,
        concepts=concepts[:8] or module.concepts[:4],
        principles=principles[:8] or module.principles[:4],
        practical_rules=practical_rules[:6],
        evaluation_rules=evaluation_rules[:6],
        examples=examples[:4],
        exceptions=exceptions[:4],
        styles=styles[:2],
        fabrics=fabrics[:4],
        dress_codes=dress_codes[:2],
    )


def _filter_items(items, *, occasion: str, season: str, style: str):
    if not items:
        return []
    filtered = [
        item
        for item in items
        if _tags_match(item.tags, occasion=occasion, season=season, style=style)
    ]
    return filtered or items[:4]


def _tags_match(
    tags: list[str],
    *,
    occasion: str,
    season: str,
    style: str,
) -> bool:
    if not tags:
        return True
    normalized = {tag.lower().replace("_", " ") for tag in tags}
    tokens = {token for token in (occasion, season, style) if token}
    return not tokens or bool(normalized.intersection(tokens))


def _normalize(value: str | None) -> str:
    return (value or "").strip().lower().replace("_", " ")


def _matches_style(candidate: str, requested: str) -> bool:
    if not requested:
        return False
    normalized_candidate = candidate.lower().replace("_", " ")
    return requested in normalized_candidate or normalized_candidate in requested


def _style_tokens(style_id: str) -> tuple[str, ...]:
    return tuple(token for token in style_id.lower().replace("_", " ").split() if token)
