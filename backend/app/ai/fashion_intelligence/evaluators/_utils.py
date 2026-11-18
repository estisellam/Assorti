"""Shared helpers for fashion evaluator modules."""

from __future__ import annotations

from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext, ModuleEvaluationResult
from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, DressCodeKnowledge, FashionKnowledgeBundle
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief

_NEUTRALS = frozenset(
    {"black", "white", "gray", "grey", "beige", "cream", "navy", "brown", "tan", "neutral"}
)
_WARM = frozenset({"red", "orange", "yellow", "coral", "rust", "burgundy", "camel", "brown"})
_COOL = frozenset({"blue", "navy", "green", "teal", "purple", "lavender", "grey", "gray"})


def item_colors(candidate: OutfitCandidateBrief) -> list[str]:
    colors: list[str] = []
    for item in candidate.items:
        color = str(item.get("color") or "").strip().lower()
        if color:
            colors.append(color)
    return colors


def item_materials(candidate: OutfitCandidateBrief) -> list[str]:
    materials: list[str] = []
    for item in candidate.items:
        material = str(item.get("material") or "").strip().lower()
        if material:
            materials.append(material)
    return materials


def item_styles(candidate: OutfitCandidateBrief) -> list[str]:
    styles: list[str] = []
    for item in candidate.items:
        style = str(item.get("style") or "").strip().lower()
        if style:
            styles.append(style)
    return styles


def item_categories(candidate: OutfitCandidateBrief) -> list[str]:
    return [str(item.get("category") or "").strip().lower() for item in candidate.items if item.get("category")]


def build_result(
    *,
    module_id: str,
    name: str,
    score: float,
    confidence: float,
    principles: list[str],
    explanation: str,
) -> ModuleEvaluationResult:
    return ModuleEvaluationResult(
        module_id=module_id,
        name=name,
        score=round(min(10.0, max(0.0, score)), 2),
        confidence=round(min(1.0, max(0.0, confidence)), 2),
        applied_principles=[
            AppliedFashionPrinciple(module_id=module_id, principle=principle)
            for principle in principles
        ],
        explanation=explanation,
    )


def style_requested(context: CandidateEvaluationContext) -> str:
    return (context.style or "").lower().replace("_", " ")


def occasion_requested(context: CandidateEvaluationContext) -> str:
    return (context.occasion or "").lower().replace("_", " ")


def colors_are_neutral(colors: list[str]) -> bool:
    return bool(colors) and all(color in _NEUTRALS for color in colors)


def warm_cool_balance(colors: list[str]) -> tuple[int, int]:
    warm = sum(1 for color in colors if any(token in color for token in _WARM))
    cool = sum(1 for color in colors if any(token in color for token in _COOL))
    return warm, cool


def knowledge_bundle(context: CandidateEvaluationContext) -> FashionKnowledgeBundle | None:
    """Return attached professional fashion knowledge, if any."""
    return context.fashion_knowledge


def dress_codes_from_context(context: CandidateEvaluationContext) -> list[DressCodeKnowledge]:
    """Return dress-code knowledge slices attached to the evaluation context."""
    bundle = knowledge_bundle(context)
    if bundle is None:
        return []
    dress_codes: list[DressCodeKnowledge] = []
    for knowledge_slice in bundle.retrieved_slices:
        dress_codes.extend(knowledge_slice.dress_codes)
    return dress_codes


def score_dress_code_alignment(
    categories: list[str],
    dress_code: DressCodeKnowledge,
) -> tuple[float, list[str]]:
    """Score category alignment against one structured dress code."""
    joined = " ".join(categories)
    principles: list[str] = []
    score = 0.0
    for forbidden in dress_code.forbidden_garments:
        token = forbidden.lower()
        if token and token in joined:
            return -1.5, [f"Forbidden for {dress_code.name}: {forbidden}"]
    matches = sum(
        1 for garment in dress_code.acceptable_garments if garment.lower() in joined
    )
    if matches:
        score += min(1.5, matches * 0.5)
        principles.append(f"{dress_code.name} dress code")
    return score, principles


def style_profiles_from_context(context: CandidateEvaluationContext):
    """Return style profile knowledge attached to the evaluation context."""
    bundle = knowledge_bundle(context)
    if bundle is None:
        return []
    profiles = []
    for knowledge_slice in bundle.retrieved_slices:
        profiles.extend(knowledge_slice.styles)
    return profiles


def fabrics_from_context(context: CandidateEvaluationContext):
    """Return fabric knowledge attached to the evaluation context."""
    bundle = knowledge_bundle(context)
    if bundle is None:
        return []
    fabrics = []
    for knowledge_slice in bundle.retrieved_slices:
        fabrics.extend(knowledge_slice.fabrics)
    return fabrics
